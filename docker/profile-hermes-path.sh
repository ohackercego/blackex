# shellcheck shell=sh
# Installed as /etc/profile.d/blackex.sh. Debian's /etc/profile resets PATH for
# every login shell (`bash -l`, `docker exec <c> bash -l`, ssh, the terminal
# tool's background `bash -lic`), dropping the image's ENV PATH dirs, so bare
# `blackex` exits 127 there. Put them back in the ENV PATH order; dirs a login
# PATH already lists keep their position.
__blackex_dirs="/opt/blackex/.venv/bin /opt/blackex/bin"
# The blackex user's ~/.local/bin (profile wrappers, pip --user, uv tool) lives on
# the blackex-writable data volume: only non-root shells get it, after the venv bin.
[ "$(/usr/bin/id -u)" = 0 ] || __blackex_dirs="/opt/data/.local/bin $__blackex_dirs"
for __blackex_p in $__blackex_dirs; do
    case ":$PATH:" in
        *":$__blackex_p:"*) ;;
        *) PATH="$__blackex_p:$PATH" ;;
    esac
done
unset __blackex_p __blackex_dirs
export PATH
