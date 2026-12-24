/**
 * Which persisted keys are machine-level UI preferences (#145213).
 *
 * Only these leave localStorage for the machine's shared store, so native
 * Desktop and every browser that opens this machine's Webapp show the same
 * choices. Scoped families keep their scope inside the key name (a
 * `….profile.<name>` or per-connection suffix): only the location changes.
 *
 * Deliberately NOT here (they stay in this browser/window):
 * - credentials, grants and connection config: gateway registry, custom model
 *   endpoints, plugin decisions and preview-script grants, embed permissions;
 * - per-window or per-device runtime state: layout tree, open tiles and tabs,
 *   last route/session, scroll, zoom, pet and popout geometry, keep-awake;
 * - drafts, queues, journals and caches: composer queue, in-flight turns,
 *   pending/prepared submissions, previews, pricing, backend skin cache, the
 *   "provider configured" onboarding cache (each backend answers that itself);
 * - one-off notices: butterbar, update and real-profile prompts.
 */

const SHARED_KEYS: ReadonlySet<string> = new Set([
  // Appearance.
  'blackex-desktop-theme-v2',
  'blackex-desktop-mode-v1',
  'blackex-desktop-profile-themes-v1',
  'blackex-desktop-profile-modes-v1',
  'blackex-desktop-user-themes-v1',
  'blackex.desktop.backdrop.v1',
  'blackex.desktop.chat-text-scale.v1',
  'blackex.desktop.edgeHoverReveal.v1',
  'blackex.desktop.interfaceMode.v1',
  'blackex.desktop.portalAccent.v1',
  'blackex.desktop.portalArtwork.v1',
  'blackex.desktop.portalDensity.v1',
  'blackex.desktop.portalReadingWidth.v1',
  'blackex.desktop.portalSidebarStyle.v1',
  'blackex.desktop.textDirection',
  'blackex.desktop.translucency.v2',
  'blackex.desktop.user-bubble-transparency.v1',
  // Sessions sidebar and profile rail.
  'blackex.desktop.agentShell.v1',
  'blackex.desktop.agentsGroupedByWorkspace',
  'blackex.desktop.profileColors',
  'blackex.desktop.profileOrder',
  'blackex.desktop.profileRailVisible',
  'blackex.desktop.sessionListDensity',
  'blackex.desktop.sessionOrder',
  'blackex.desktop.sessionOrder.manual',
  'blackex.desktop.showAllProfiles',
  'blackex.desktop.sidebarAgentsGrouped.allProfiles',
  'blackex.desktop.sidebarCardRows',
  'blackex.desktop.sidebarGrouping',
  'blackex.desktop.sidebarGrouping.allProfiles',
  'blackex.desktop.sidebarHideMessaging',
  'blackex.desktop.sidebarRowMeta',
  'blackex.desktop.sidebarShowAllSessions',
  'blackex.desktop.sidebarShowArchived',
  'blackex.desktop.sidebarSortKey',
  // Status bar.
  'blackex.desktop.statusbarHidden.v2',
  'blackex.desktop.statusbarOrder.v1',
  'blackex.desktop.statusbarVisible.v2',
  // Transcript and tools.
  'blackex.desktop.hideThreadTimeline',
  'blackex.desktop.reasoning.collapsedByDefault',
  'blackex.desktop.toolView.hideCodeDiffs',
  'blackex.desktop.toolView.technical',
  // Shell, panes and behaviour.
  'blackex.desktop.alwaysExternalLinks.v1',
  'blackex.desktop.capabilities.catalogCardView',
  'blackex.desktop.composerAutopredict.v1',
  'blackex.desktop.composerPopout.enabled',
  'blackex.desktop.composerPopout.gesturesEnabled',
  'blackex.desktop.files.showIgnored',
  'blackex.desktop.keybinds',
  'blackex.desktop.layoutPresets.v2',
  'blackex.desktop.panesFlipped',
  'blackex.desktop.tabStripDefault',
  'blackex.desktop.titlebarAppActions',
  // Guidance: what the user already skipped, saw or dismissed does not come
  // back in every new browser or origin (#145600).
  'blackex-onboarding-skipped-v1',
  'blackex.desktop.guidance.v1',
  'blackex.desktop.tips.last.v1',
  'blackex.desktop.tips.next.v1',
  'blackex.desktop.tips.retired.v1',
  'blackex.desktop.tips.rotation.v1',
  'blackex.desktop.tips.shownAt.v1',
  'blackex.desktop.tours.v1',
  // Sound and media.
  'blackex.desktop.autoSpeakReplies',
  'blackex.desktop.completionSoundVariantId',
  'blackex.desktop.completionSoundVolume',
  'blackex.desktop.hapticsMuted',
  'blackex.desktop.videoPlaybackSpeed',
  // Model picker.
  'blackex.desktop.collapsed-providers',
  'blackex.desktop.favorite-models',
  // visible-models is a diff against known-models: they only make sense together.
  'blackex.desktop.known-models',
  'blackex.desktop.model-presets',
  'blackex.desktop.visible-models'
])

/** Families whose scope rides in the key suffix (gateway aliases/order/collapsed). */
const SHARED_PREFIXES: readonly string[] = ['blackex.desktop.sidebar.gatewayGroups.v1.']

export function isSharedPreferenceKey(key: string): boolean {
  return SHARED_KEYS.has(key) || SHARED_PREFIXES.some(prefix => key.startsWith(prefix))
}
