"""Engine (ARTEX server/engine.go) no Blackex: o loop fechado.

- Roda o planner loop + N worker loops para uma tarefa.
- Os loops existem mesmo sem LLM (no-op ate haver); acordam quando o
  grafo muda (debounce) e quando um worker termina.
- Sandbox obrigatória: se o modo exigir sandbox e o runner nao responder,
  a tarefa PAUSA sem fallback local (mesma semantica do ARTEX_SANDBOX=required).
- Budget da tarefa governa as rodadas (orcamento.py).
"""
from __future__ import annotations

import threading
import time
from dataclasses import dataclass, field

from .grafo import GrafoBlackex
from .planner_worker import Planner, Worker
from .orcamento import BudgetLedger


@dataclass
class EngineConfig:
    workers: int = 2
    debounce_s: float = 5.0
    max_workers_fundo: int = 4   # o TETO de subprocessos LLM simultaneos
    max_workers_total: int = 500 # o teto acumulado
    intervalo_s: float = 2.0
    sandbox_required: bool = False
    sandbox_health: callable = None  # callable[()] -> bool


@dataclass
class EstadoTarefa:
    id: int
    pausada: bool = False
    motivo_pausa: str = ""
    rodadas: int = 0
    parada: threading.Event = field(default_factory=threading.Event)


class Engine:
    """O loop fechado do ARTEX: planner acorda, emite intents, workers
    executam, write-back acorda o planner de novo.

    Modos de worker (padrao: fundo):
    - 'fundo': cada intent despacha um SUBAGENTE real (padrao Worker.Execute
      do ARTEX) e a rodada nao espera — o write-back chega quando o subagente
      termina (o callback grava no grafo e acorda o planner). O chat/operador
      acompanha por status/report; o engajamento vive fora dos turnos do chat.
    - 'local': threads com as acoes registradas (testes e uso sem agente).
    """

    def __init__(self, grafo: GrafoBlackex, cfg: EngineConfig | None = None,
                 ledger: BudgetLedger | None = None,
                 acoes_worker: dict | None = None,
                 modo_worker: str = "fundo",
                 despachante=None, alvo_engajamento: str = "") -> None:
        self.g = grafo
        self._alvo_engajamento = alvo_engajamento
        self.cfg = cfg or EngineConfig()
        self.planner = Planner(grafo)
        self.worker = Worker(grafo)
        self.ledger = ledger or BudgetLedger()
        # acoes por nome de intent (modo local)
        self.acoes = acoes_worker or {}
        self.modo = modo_worker
        # o despachante real de subagentes (especialistas.construir_despachante)
        self.despachante = despachante
        self._em_voo: dict[int, threading.Thread] = {}
        self._wake = threading.Event()
        self._threads: list[threading.Thread] = []
        self._estado: EstadoTarefa | None = None

    def acordar(self) -> None:
        """Wake-up: qualquer mudanca no grafo acorda o planner (debounced)."""
        self._wake.set()

    def _sandbox_ok(self) -> tuple[bool, str]:
        if not self.cfg.sandbox_required:
            return True, ""
        if self.cfg.sandbox_health is None:
            return False, "sandbox runner unavailable: task paused, no local fallback"
        try:
            if self.cfg.sandbox_health():
                return True, ""
            return False, "sandbox runner unavailable: task paused, no local fallback"
        except Exception as e:
            return False, f"sandbox health check failed: {e}"

    def _procura_acao(self, titulo: str):
        for chave, fn in self.acoes.items():
            if chave.lower() in titulo.lower():
                return fn
        return None

    def _rodada(self, estado: EstadoTarefa) -> None:
        """Uma rodada: planner emite, workers executam, budget governa."""
        # steering (padrao steer_work do ARTEX): o operador muda o rumo da
        # tarefa VIVA — goal novo, constraint nova ou parada — nada se perde
        try:
            for cmd in self.g.ler_steer_pendente():
                if cmd["comando"] == "parar":
                    estado.parada.set()
                    return
                if cmd["comando"] == "goal novo" and cmd["alvo"]:
                    (gid,) = self.g.definir_goals([cmd["alvo"]])
                if cmd["comando"] == "intente" and cmd["alvo"]:
                    ov = self.g.overview()
                    aberto = next((g for g in ov["goals"] if g["estado"] == "aberto"), None)
                    self.g.add_intent(aberto["id"] if aberto else None, cmd["alvo"])
        except Exception as e:
            print(f"[engine] steer falhou: {type(e).__name__}: {e}", flush=True)
        if not self.ledger.permitido():
            return
        medidor = self.ledger.abrir_rodada_planner()
        decisao = self.planner.rodada()
        medidor.registrar(turnos=1)  # conta ANTES de fechar
        # round acceptance (paridade ARTEX): goal aberto + frontier nao vazio
        # e o planner parou = o planner DEVE despachar
        from .paridade import round_acceptance, wrapup_mensagem
        exigencia = round_acceptance(self.g, decisao)
        if exigencia:
            decisao.intents.append(f"cobrir: {exigencia}")
            decisao.motivos.append(exigencia)
        self.ledger.fechar_rodada_planner()
        estado.rodadas += 1
        # RETOMADA (o padrao do ARTEX: worker morto -> o intent volta para a
        # fila): os intents abertos de rodadas anteriores que perderam o worker
        # entram na fila de despacho desta rodada.
        intents_criados = [i["id"] for i in self.g.overview()["intents"]
                           if i["estado"] == "aberta"]
        for titulo, motivo in zip(decisao.intents, decisao.motivos):
            # 0..N intents por rodada; 0 com motivo e legitimo (padrao ARTEX)
            ov = self.g.overview()
            goal_aberto = next((g for g in ov["goals"] if g["estado"] == "aberto"), None)
            iid = self.g.add_intent(goal_aberto["id"] if goal_aberto else None, titulo)
            intents_criados.append(iid)
        for gid, aid in decisao.prove:
            pass  # prove_goal ja foi feito pelo planner (grafo)
        # workers: executa os intents criados nesta rodada
        for iid in intents_criados:
            if not self.ledger.permitido():
                break
            intent = next((i for i in self.g.overview()["intents"]
                           if i["id"] == iid), None)
            if intent is None:
                continue
            self._dispatched_total = getattr(self, "_dispatched_total", 0) + 1
            if (len(self._em_voo) >= self.cfg.max_workers_fundo
                    or self._dispatched_total > self.cfg.max_workers_total):
                continue  # fica aberta para a proxima rodada (o teto protege o CPU)
            if self.modo == "fundo" and self.despachante is not None:
                # MODO FUNDO (padrao Worker.Execute do ARTEX): o intent vai
                # para um SUBAGENTE real em thread; a rodada NAO espera —
                # o write-back acorda o planner quando o subagente terminar.
                self._em_voo[iid] = threading.Thread(
                    target=self._worker_em_fundo, args=(iid, intent),
                    daemon=True)
                self._em_voo[iid].start()
                self.ledger.registrar_worker(steps=1)
                continue
            fn = self._procura_acao(intent["titulo"])
            if fn is None:
                # sem acao registrada: o intent fica aberta para o subagente
                continue
            try:
                resultado = fn(intent["titulo"])
                self.worker.executar(iid, lambda: resultado)
            except Exception as e:
                self.worker.executar(iid, lambda: (_ for _ in ()).throw(e))
        self.acordar()  # write-back acorda o planner

    def _worker_em_fundo(self, iid: int, intent: dict) -> None:
        """Executa UM intent via subagente e escreve de volta no grafo.
        O alvo e a tecnica REAIS alimentam a memoria preditiva (o contexto
        certo: cms:wordpress, api:rest... nao 'generico')."""
        titulo = intent.get("titulo", "")
        alvo = self._alvo_engajamento
        objetivo = titulo
        # a tecnica: o titulo do intent nomeia a classe (recon, verify, race...)
        tecnica = "generico"
        for chave in ("recon", "verify_sqli", "verify_timing", "race_http",
                      "raw_http", "oob_probe", "desync_probe", "nuclei_scan",
                      "http_probe", "batch_probe", "ct_expand"):
            if chave in titulo.lower():
                tecnica = chave
                break
        try:
            resultado = self.despachante(alvo, objetivo)
        except Exception as e:
            resultado = {"estado": "BLOCKED",
                         "motivo": f"{type(e).__name__}: {e}"}
        try:
            self.worker.executar(iid, lambda: resultado)
        except Exception:
            pass
        finally:
            self._em_voo.pop(iid, None)
            self.acordar()  # write-back acorda o planner

    def rodar(self, goal_id: int, em_segundo_plano: bool = False) -> EstadoTarefa:
        """Inicia o loop para uma tarefa (goal). Threads daemon; parar()
        encerra."""
        ok, motivo = self._sandbox_ok()
        if not ok:
            # mesmo comportamento do ARTEX: pausa a tarefa, sem fallback local
            est = EstadoTarefa(id=goal_id, pausada=True, motivo_pausa=motivo)
            return est
        est = EstadoTarefa(id=goal_id)
        self._estado = est
        th = threading.Thread(target=self._loop, args=(est,), daemon=True)
        self._threads.append(th)
        th.start()
        return est

    def _loop(self, est: EstadoTarefa) -> None:
        while not est.parada.is_set():
            self._wake.wait(timeout=self.cfg.intervalo_s)
            self._wake.clear()
            # debounce (ARTEX engine.go: runRound coalesca a rajada de
            # wake-ups): cada rodada consome o intervalo, senao o loop
            # livre queima o orcamento de steps em rounds vazias
            time.sleep(self.cfg.debounce_s)
            if est.parada.is_set():
                break
            try:
                self._rodada(est)
            except Exception as e:
                # o loop nunca morre por uma rodada ruim — mas o erro fica
                # no log do daemon (engajamento.log) para o operador ver
                print(f"[engine] rodada falhou: {type(e).__name__}: {e}",
                      flush=True)
            # fim natural: goals existem e todos provados (ou sem goals)
            goals = self.g.overview()["goals"]
            if goals and all(g["estado"] == "provado" for g in goals):
                break
            if not self.ledger.permitido():
                break  # orcamento esgotado: para com o que foi provado

    def parar(self) -> None:
        if self._estado is not None:
            self._estado.parada.set()
        self.acordar()
