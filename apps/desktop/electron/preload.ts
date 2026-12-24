import { contextBridge, ipcRenderer, webFrame, webUtils } from 'electron'

import { unwrapCloudSignInIpc } from '../../shared/src/cloud-signin-ipc'

import type { DesktopDefaultProfileChange, DesktopProfileRoute } from './desktop-profile'
import type { LaunchFacts } from './feature-flags'
import type { GatewayServiceBridge, GatewayServiceStatus } from './gateway-service-types'
import type { HudModifierApi, HudModifierStatus } from './hud-modifier-types'
import type { UserDeviceBridge } from './user-device/bridge-types'
import { customWindowControlsEnabled } from './window-controls'

// Which translucency the OS can back. Asked synchronously because the renderer
// needs it before its first paint, and answered by main because deciding it
// needs `os.release()` — a sandboxed preload may only require electron, events,
// timers and url, so importing node:os here throws before contextBridge runs
// and takes the ENTIRE bridge down with it (window.blackexDesktop undefined =>
// "Desktop IPC bridge is unavailable"). No reply means no glass, which degrades
// to an ordinary opaque window rather than a page thinned over nothing.
const translucencySupport = ipcRenderer.sendSync('blackex:translucency:support')
const hudWindowing = ipcRenderer.sendSync('blackex:hud:windowing')
const hudNativeDrag = hudWindowing?.nativeDrag === true

const launchFlags: Partial<LaunchFacts> | undefined = ipcRenderer.sendSync('blackex:feature-flags')

// Local, sanitized skin payload for the first renderer theme paint. This does
// not wait on `gateway.ready`, so an unreachable remote primary cannot force
// the built-in palette over the skin configured on this machine.
const localSkin = ipcRenderer.sendSync('blackex:skin:local')

// This machine's UI preferences store (#145213), read before the first paint so
// a preference set in another window or in this machine's Webapp paints at once.
const uiPreferencesSnapshot = ipcRenderer.sendSync('blackex:ui-preferences:snapshot')

// Remember notifications even while the renderer is still booting with an old descriptor.
const endedLogins = new Set<string>()
const logoutListeners = new Set<(id: string) => void>()
ipcRenderer.on('blackex:remote-logout', (_event, id) => {
  endedLogins.add(id)
  logoutListeners.forEach(listener => listener(id))
})

contextBridge.exposeInMainWorld('blackexDesktop', {
  onRemoteLogout: callback => {
    endedLogins.forEach(id => callback(id))
    logoutListeners.add(callback)

    return () => logoutListeners.delete(callback)
  },
  glassSupported: translucencySupport?.glass === true,
  translucencySupported: translucencySupport?.translucency === true,
  // Launch-flag fact: the app was started with --local, so the renderer may
  // show the local-models surfaces. Static for the window's lifetime.
  localModelsEnabled: launchFlags?.localModels === true,
  remoteOnlyBackend: launchFlags?.remoteOnlyBackend === true,
  // Dev-only launch fact: an unpackaged app started with --fresh-install, so
  // onboarding treats this launch as a fresh install. Always false when packaged.
  assumeFreshInstall: launchFlags?.assumeFreshInstall === true,
  // This app launch's id: the same in every window until the app quits.
  launchId: typeof launchFlags?.launchId === 'string' ? launchFlags.launchId : undefined,
  localSkin: localSkin && typeof localSkin === 'object' ? localSkin : null,
  uiPreferences: {
    snapshot: uiPreferencesSnapshot && typeof uiPreferencesSnapshot === 'object' ? uiPreferencesSnapshot : null,
    read: () => ipcRenderer.invoke('blackex:ui-preferences:read'),
    write: payload => ipcRenderer.invoke('blackex:ui-preferences:write', payload),
    onChanged: callback => {
      const listener = (_event, snapshot) => callback(snapshot)
      ipcRenderer.on('blackex:ui-preferences:changed', listener)

      return () => ipcRenderer.removeListener('blackex:ui-preferences:changed', listener)
    }
  },
  getConnection: (profile, opts) => ipcRenderer.invoke('blackex:connection', profile, opts).then(unwrapCloudSignInIpc),
  // Loopback origin that hosts YouTube's player for the file:// renderer.
  getEmbedHostOrigin: () => ipcRenderer.invoke('blackex:embed-host:origin'),
  // Registry-scoped backend resolution: { connectionId, profile } → descriptor.
  getConnectionFor: payload => ipcRenderer.invoke('blackex:connection:for', payload).then(unwrapCloudSignInIpc),
  getProfileRoutes: (profiles, connectionId) =>
    ipcRenderer.invoke('blackex:plugin-profile-routes', profiles, connectionId),
  relayOwnerId: () => ipcRenderer.invoke('blackex:relay-owner-id'),
  revalidateConnection: (opts?: { connectionId?: null | string; force?: boolean; primary?: boolean }) =>
    ipcRenderer.invoke('blackex:connection:revalidate', opts),
  getGatewayWsUrl: (profile, options) =>
    ipcRenderer
      .invoke('blackex:gateway:ws-url', profile, options?.wake ? { wake: true } : undefined)
      .then(unwrapCloudSignInIpc),
  // Registry-scoped fresh WS URL: { connectionId, profile } → result shape of
  // getGatewayWsUrl, minted against that connection's backend.
  getGatewayWsUrlFor: payload => ipcRenderer.invoke('blackex:gateway:ws-url-for', payload).then(unwrapCloudSignInIpc),
  // { connectionId, profile, pluginId, path } → one-use local plugin socket URL, null, or { refused: 'permission' }.
  getPluginWsUrl: payload => ipcRenderer.invoke('blackex:plugin:ws-url', payload),
  // Union agent roster across every registered connection.
  getAgentRoster: () => ipcRenderer.invoke('blackex:agents:roster'),
  // Main → renderer: a source the last enumeration deferred can now be enumerated (a cold-start
  // Blackex Cloud listing resolved and named the machine awake), so a mounted roster re-pulls now
  // instead of waiting for a window focus. Carries no payload: nothing in the registry changed.
  onAgentRosterChanged: callback => {
    const listener = () => callback()
    ipcRenderer.on('blackex:agents:roster-changed', listener)

    return () => ipcRenderer.removeListener('blackex:agents:roster-changed', listener)
  },
  openSessionWindow: (sessionId, opts) => ipcRenderer.invoke('blackex:window:openSession', sessionId, opts),
  openSessionInTerminal: (sessionId, opts) => ipcRenderer.invoke('blackex:window:openInTerminal', sessionId, opts),
  openWindow: (options?: DesktopProfileRoute) => ipcRenderer.invoke('blackex:window:openInstance', options),
  openBrowserWindow: tabId => ipcRenderer.invoke('blackex:window:openBrowser', tabId),
  windowRelay: {
    send: payload => ipcRenderer.send('blackex:window:relay', payload),
    onMessage: callback => {
      const listener = (_event, payload) => callback(payload)
      ipcRenderer.on('blackex:window:relay', listener)

      return () => ipcRenderer.removeListener('blackex:window:relay', listener)
    }
  },
  onBrowserPopoutClosed: callback => {
    const listener = (_event, tabId) => callback(tabId)
    ipcRenderer.on('blackex:browser-popout:closed', listener)

    return () => ipcRenderer.removeListener('blackex:browser-popout:closed', listener)
  },
  claimAmbientCue: key => ipcRenderer.invoke('blackex:ambient:claim', key),
  windowControls: {
    custom: customWindowControlsEnabled(),
    minimize: () => ipcRenderer.send('blackex:window-control', 'minimize'),
    toggleMaximize: () => ipcRenderer.send('blackex:window-control', 'toggle-maximize'),
    close: () => ipcRenderer.send('blackex:window-control', 'close')
  },
  wakeIndicator: {
    getState: () => ipcRenderer.invoke('blackex:wake-indicator:get'),
    setState: state => ipcRenderer.send('blackex:wake-indicator:set', state),
    onState: callback => {
      const listener = (_event, state) => callback(state)
      ipcRenderer.on('blackex:wake-indicator:state', listener)

      return () => ipcRenderer.removeListener('blackex:wake-indicator:state', listener)
    }
  },
  chatOnboarding: {
    size: mode => ipcRenderer.send('blackex:window:size', mode)
  },
  petOverlay: {
    // Main renderer → main process: window lifecycle + drag. `request` is
    // `{ bounds, screen }`; resolves with the screen bounds it actually used.
    open: request => ipcRenderer.invoke('blackex:pet-overlay:open', request),
    close: () => ipcRenderer.invoke('blackex:pet-overlay:close'),
    setBounds: bounds => ipcRenderer.send('blackex:pet-overlay:set-bounds', bounds),
    setIgnoreMouse: ignore => ipcRenderer.send('blackex:pet-overlay:ignore-mouse', ignore),
    // Flip the overlay focusable (and focus it) while the composer needs keys.
    setFocusable: focusable => ipcRenderer.send('blackex:pet-overlay:set-focusable', focusable),
    // Main renderer → overlay (forwarded by main): push the latest pet state.
    pushState: payload => ipcRenderer.send('blackex:pet-overlay:state', payload),
    // Overlay → main renderer (forwarded by main): pop back in / composer submit.
    control: payload => ipcRenderer.send('blackex:pet-overlay:control', payload),
    // Overlay subscribes to state pushes.
    onState: callback => {
      const listener = (_event, payload) => callback(payload)
      ipcRenderer.on('blackex:pet-overlay:state', listener)

      return () => ipcRenderer.removeListener('blackex:pet-overlay:state', listener)
    },
    // Main renderer subscribes to overlay control messages.
    onControl: callback => {
      const listener = (_event, payload) => callback(payload)
      ipcRenderer.on('blackex:pet-overlay:control', listener)

      return () => ipcRenderer.removeListener('blackex:pet-overlay:control', listener)
    }
  },
  // HUD mode: the chrome-free floating chat. A full app renderer (own gateway)
  // sized as a floating bar, so it mounts the real composer. Main owns the
  // window; `onChanged` keeps every window's toggle truthful.
  hud: {
    nativeDrag: hudNativeDrag,
    windowing: {
      clientPlacement: hudWindowing?.clientPlacement !== false,
      controlDrag: hudWindowing?.controlDrag === true,
      nativeDrag: hudNativeDrag,
      solid: hudWindowing?.solid === true,
      workspaceTransfer: hudWindowing?.workspaceTransfer === true
    },
    open: request => ipcRenderer.invoke('blackex:hud:open', request),
    close: () => ipcRenderer.invoke('blackex:hud:close'),
    setIgnoreMouse: ignore => ipcRenderer.send('blackex:hud:ignore-mouse', ignore),
    beginMove: () => ipcRenderer.send('blackex:hud:begin-move'),
    endMove: () => ipcRenderer.send('blackex:hud:end-move'),
    moveBy: delta => ipcRenderer.send('blackex:hud:move-by', delta),
    setWorkspaceTransfer: transferring => ipcRenderer.send('blackex:hud:workspace-transfer', transferring),
    setBounds: bounds => ipcRenderer.send('blackex:hud:set-bounds', bounds),
    resetLayout: () => ipcRenderer.invoke('blackex:hud:reset-layout'),
    // Whether the band covers the window below the bar. Main pairs it with the
    // user's translucency setting to decide the native frost (macOS vibrancy /
    // Windows 11 DWM backdrop) — see hudFrostFor.
    setFrost: showing => ipcRenderer.invoke('blackex:hud:frost', showing),
    // The HUD tells main which session it is on; main hands that back to the
    // app window when the HUD closes, so the app can re-home onto it.
    setSession: sessionId => ipcRenderer.send('blackex:hud:session', sessionId),
    onGoto: callback => {
      const listener = (_event, sessionId) => callback(sessionId)
      ipcRenderer.on('blackex:hud:goto', listener)

      return () => ipcRenderer.removeListener('blackex:hud:goto', listener)
    },
    onChanged: callback => {
      const listener = (_event, state) => callback(state)
      ipcRenderer.on('blackex:hud:changed', listener)

      return () => ipcRenderer.removeListener('blackex:hud:changed', listener)
    },
    // Linux only, and silent elsewhere: where the cursor is, in page
    // coordinates, or null when it has left the window. Stands in for the
    // mousemove that `setIgnoreMouseEvents(true, { forward: true })` delivers on
    // macOS and Windows but not here.
    onCursor: callback => {
      const listener = (_event, point) => callback(point)
      ipcRenderer.on('blackex:hud:cursor', listener)

      return () => ipcRenderer.removeListener('blackex:hud:cursor', listener)
    },
    // Main's game-overlay watch: whether a fullscreen app (a game) is under
    // the HUD, so the renderer can step back to the low-opacity overlay
    // treatment while one owns the screen.
    onGameOverlay: callback => {
      const listener = (_event, state) => callback(state)
      ipcRenderer.on('blackex:hud:game-overlay', listener)

      return () => ipcRenderer.removeListener('blackex:hud:game-overlay', listener)
    }
  },
  hudModifier: {
    getSettings: () => ipcRenderer.invoke('blackex:hud-modifier:settings:get'),
    setEnabled: enabled => ipcRenderer.invoke('blackex:hud-modifier:settings:set', enabled),
    openPermissionSettings: () => ipcRenderer.invoke('blackex:hud-modifier:permission'),
    onStatus: callback => {
      const listener = (_event: Electron.IpcRendererEvent, status: HudModifierStatus) => callback(status)
      ipcRenderer.on('blackex:hud-modifier:status', listener)

      return () => ipcRenderer.removeListener('blackex:hud-modifier:status', listener)
    }
  } satisfies HudModifierApi,
  // macOS native screenshot gesture; captures require a main-issued request.
  screenshot:
    process.platform === 'darwin'
      ? {
          getSettings: () => ipcRenderer.invoke('blackex:screenshot:settings:get'),
          setEnabled: enabled => ipcRenderer.invoke('blackex:screenshot:settings:set', enabled),
          openPermissionSettings: kind => ipcRenderer.invoke('blackex:screenshot:permission', kind),
          capture: requestId => ipcRenderer.invoke('blackex:screenshot:capture', requestId),
          onStatus: callback => {
            const listener = (_event, status) => callback(status)
            ipcRenderer.on('blackex:screenshot:status', listener)

            return () => ipcRenderer.removeListener('blackex:screenshot:status', listener)
          },
          onRequest: callback => {
            const channel = 'blackex:screenshot:request'
            const listener = (_event, requestId) => callback(requestId)

            if (ipcRenderer.listenerCount(channel) === 0) {
              ipcRenderer.send('blackex:screenshot:subscribe', true)
            }

            ipcRenderer.on(channel, listener)

            return () => {
              ipcRenderer.removeListener(channel, listener)

              if (ipcRenderer.listenerCount(channel) === 0) {
                ipcRenderer.send('blackex:screenshot:subscribe', false)
              }
            }
          }
        }
      : undefined,
  // Quick Entry: the global-hotkey mini composer window. Main owns the OS
  // shortcut + the persisted preference; the quick window only captures text
  // and hands it back, and the primary renderer submits it through the normal
  // prompt path.
  quickEntry: {
    getSettings: () => ipcRenderer.invoke('blackex:quick-entry:settings:get'),
    setSettings: patch => ipcRenderer.invoke('blackex:quick-entry:settings:set', patch),
    // Invoke returns the delivery result so the draft is not lost (#85590).
    submit: payload => ipcRenderer.invoke('blackex:quick-entry:submit', payload),
    // Main cannot invoke the primary renderer, so it receives this ack (#85590).
    ackSubmit: (correlationId, result) => ipcRenderer.send('blackex:quick-entry:ack', { correlationId, result }),
    dismiss: () => ipcRenderer.send('blackex:quick-entry:dismiss'),
    // Quick window only: other apps' windows by name, capture of the one picked,
    // and dropping a captured image the user removed before sending.
    listWindows: () => ipcRenderer.invoke('blackex:quick-entry:windows'),
    captureWindow: choiceId => ipcRenderer.invoke('blackex:quick-entry:capture-window', choiceId),
    releaseWindow: attachmentId => ipcRenderer.invoke('blackex:quick-entry:release-window', attachmentId),
    // Primary renderer → main → quick window: gateway connection state + the
    // recent-session options the target picker offers. Main caches the latest
    // payload so a freshly spawned quick window starts from truth.
    pushState: payload => ipcRenderer.send('blackex:quick-entry:state', payload),
    // Quick window subscribes to those pushes.
    onState: callback => {
      const listener = (_event, payload) => callback(payload)
      ipcRenderer.on('blackex:quick-entry:state', listener)

      return () => ipcRenderer.removeListener('blackex:quick-entry:state', listener)
    },
    // Main → primary renderer: a submit captured by the quick window.
    onSubmit: callback => {
      const listener = (_event, payload) => callback(payload)
      ipcRenderer.on('blackex:quick-entry:submit', listener)

      return () => ipcRenderer.removeListener('blackex:quick-entry:submit', listener)
    },
    // Main → quick window: you were just summoned (reset draft + refocus).
    onShown: callback => {
      const listener = () => callback()
      ipcRenderer.on('blackex:quick-entry:shown', listener)

      return () => ipcRenderer.removeListener('blackex:quick-entry:shown', listener)
    },
    // Main → quick window: the outcome of a submit whose relay already timed
    // out. Delivery is now KNOWN — reconcile the unknown state instead of
    // leaving the user to resend a prompt that may already be delivered.
    onLateResult: callback => {
      const listener = (_event, payload) => callback(payload)
      ipcRenderer.on('blackex:quick-entry:late-result', listener)

      return () => ipcRenderer.removeListener('blackex:quick-entry:late-result', listener)
    }
  },
  getBootProgress: () => ipcRenderer.invoke('blackex:boot-progress:get'),
  getConnectionConfig: profile => ipcRenderer.invoke('blackex:connection-config:get', profile),
  transferSource: profile => ipcRenderer.invoke('blackex:transfer-source', profile),
  saveConnectionConfig: payload => ipcRenderer.invoke('blackex:connection-config:save', payload),
  applyConnectionConfig: payload => ipcRenderer.invoke('blackex:connection-config:apply', payload),
  testConnectionConfig: payload => ipcRenderer.invoke('blackex:connection-config:test', payload),
  // Plugin SDK host.setProfileBackend / clearProfileBackend: main confirms
  // natively before a plugin's backend serves, or stops serving, a profile.
  setProfileBackend: payload => ipcRenderer.invoke('blackex:profile-backend:set', payload),
  confirmSetProfileBackend: payload => ipcRenderer.invoke('blackex:profile-backend:confirm-set', payload),
  clearProfileBackend: payload => ipcRenderer.invoke('blackex:profile-backend:clear', payload),
  confirmClearProfileBackend: payload => ipcRenderer.invoke('blackex:profile-backend:confirm-clear', payload),
  // Opt-in OS-keychain encryption for stored gateway secrets (default off —
  // see secret-storage-policy.ts). get never touches the OS keychain.
  getSecretStorageEncryption: () => ipcRenderer.invoke('blackex:secret-storage:get'),
  setSecretStorageEncryption: (on: boolean) => ipcRenderer.invoke('blackex:secret-storage:set', on),
  // v2 multi-connection registry: named agent sources (local / remote / cloud / ssh).
  connections: {
    list: () => ipcRenderer.invoke('blackex:connections:list'),
    save: payload => ipcRenderer.invoke('blackex:connections:save', payload),
    remove: id => ipcRenderer.invoke('blackex:connections:remove', id),
    setPrimary: id => ipcRenderer.invoke('blackex:connections:set-primary', id),
    setLaunchMode: mode => ipcRenderer.invoke('blackex:connections:set-launch-mode', mode),
    setLastUsed: id => ipcRenderer.invoke('blackex:connections:set-last-used', id),
    test: id => ipcRenderer.invoke('blackex:connections:test', id),
    updateManaged: id => ipcRenderer.invoke('blackex:connections:update-managed', id),
    // Fan out `blackex update` to every eligible registered connection.
    // Optional excludeIds skips rows the caller updates through another path.
    updateAll: options => ipcRenderer.invoke('blackex:connections:update-all', options),
    // Registry lifecycle push (main → renderer): a connection was removed or
    // materially edited, so secondaries scoped to it must be disposed (and,
    // for edits, re-dialed at the new target).
    onChanged: callback => {
      const listener = (_event, payload) => callback(payload)
      ipcRenderer.on('blackex:connections:changed', listener)

      return () => ipcRenderer.removeListener('blackex:connections:changed', listener)
    }
  },
  sshConfigHosts: () => ipcRenderer.invoke('blackex:ssh-config:hosts'),
  sshResolveHost: host => ipcRenderer.invoke('blackex:ssh-config:resolve', host),
  probeConnectionConfig: remoteUrl => ipcRenderer.invoke('blackex:connection-config:probe', remoteUrl),
  // `options` lets a registry-editor draft sign in BEFORE it is saved: the
  // main process settles the draft's connection id up front so the login
  // window writes into the per-connection cookie jar the saved entry will
  // read (not the legacy shared jar an unsaved URL would fall back to).
  oauthLoginConnectionConfig: (remoteUrl, options) =>
    ipcRenderer.invoke('blackex:connection-config:oauth-login', remoteUrl, options),
  oauthLogoutConnectionConfig: remoteUrl => ipcRenderer.invoke('blackex:connection-config:oauth-logout', remoteUrl),
  // Blackex Cloud: one system-browser sign-in powers discovery + silent
  // per-agent sign-in (portal token exchange).
  cloud: {
    status: () => ipcRenderer.invoke('blackex:cloud:status'),
    login: () => ipcRenderer.invoke('blackex:cloud:login'),
    cancelLogin: () => ipcRenderer.invoke('blackex:cloud:login-cancel'),
    loginUrl: () => ipcRenderer.invoke('blackex:cloud:login-url'),
    logout: () => ipcRenderer.invoke('blackex:cloud:logout'),
    discover: () => ipcRenderer.invoke('blackex:cloud:discover'),
    agentSignIn: (dashboardUrl, agentId) => ipcRenderer.invoke('blackex:cloud:agent-sign-in', dashboardUrl, agentId)
  },
  profile: {
    getDefault: () => ipcRenderer.invoke('blackex:profile:default:get'),
    setDefault: (route: DesktopProfileRoute) => ipcRenderer.invoke('blackex:profile:default:set', route),
    onDefaultChanged: (callback: (route: DesktopProfileRoute | null, change?: DesktopDefaultProfileChange) => void) => {
      const listener = (
        _event: Electron.IpcRendererEvent,
        route: DesktopProfileRoute | null,
        change?: DesktopDefaultProfileChange
      ) => callback(route, change)
      ipcRenderer.on('blackex:profile:default:changed', listener)

      return () => ipcRenderer.removeListener('blackex:profile:default:changed', listener)
    },
    get: () => ipcRenderer.invoke('blackex:profile:get'),
    remember: name => ipcRenderer.invoke('blackex:profile:remember', name),
    importConnections: (record: Record<string, string>) =>
      ipcRenderer.invoke('blackex:profile:connections:import', record),
    rememberConnection: (connectionId: string, profile: string) =>
      ipcRenderer.invoke('blackex:profile:connections:remember', connectionId, profile),
    set: name => ipcRenderer.invoke('blackex:profile:set', name)
  },
  // Main answers with its envelope (apps/shared/src/cloud-signin-ipc.ts): the
  // remote body, a refused Cloud sign-in, or an expected 404 (which Electron
  // would otherwise log with a stack), each its own variant, never by shape.
  api: request => ipcRenderer.invoke('blackex:api', request).then(unwrapCloudSignInIpc),
  notify: payload => ipcRenderer.invoke('blackex:notify', payload),
  notifySupported: () => ipcRenderer.invoke('blackex:notify:supported'),
  claimStartupLatency: () => ipcRenderer.invoke('blackex:startup-latency:claim'),
  requestMicrophoneAccess: () => ipcRenderer.invoke('blackex:requestMicrophoneAccess'),
  readWindowBelow: () => ipcRenderer.invoke('blackex:window:readBelow'),
  readFileDataUrl: (filePath, mode) => ipcRenderer.invoke('blackex:readFileDataUrl', filePath, mode),
  readFileDataUrlForAttach: filePath => ipcRenderer.invoke('blackex:readFileDataUrlForAttach', filePath),
  dataUrlReadMax: {
    get: () => ipcRenderer.invoke('blackex:data-url-read-max:get'),
    set: maxMb => ipcRenderer.invoke('blackex:data-url-read-max:set', maxMb)
  },
  readFileText: (filePath, options) => ipcRenderer.invoke('blackex:readFileText', filePath, options),
  readPluginSource: (filePath: string) => ipcRenderer.invoke('blackex:readPluginSource', filePath),
  selectPaths: options => ipcRenderer.invoke('blackex:selectPaths', options),
  selectSavePath: options => ipcRenderer.invoke('blackex:selectSavePath', options),
  saveTextFileAs: request => ipcRenderer.invoke('blackex:saveTextFileAs', request),
  writeClipboard: text => ipcRenderer.invoke('blackex:writeClipboard', text),
  readClipboard: () => ipcRenderer.invoke('blackex:readClipboard'),
  saveGatewayFile: payload => ipcRenderer.invoke('blackex:saveGatewayFile', payload),
  saveImageFromUrl: url => ipcRenderer.invoke('blackex:saveImageFromUrl', url),
  contextMenuEdit: command => ipcRenderer.invoke('blackex:context-menu:edit', command),
  contextMenuCopyImage: () => ipcRenderer.invoke('blackex:context-menu:copy-image'),
  contextMenuSpellcheck: action => ipcRenderer.invoke('blackex:context-menu:spellcheck', action),
  contextMenuGuestAddWord: payload => ipcRenderer.invoke('blackex:context-menu:guest-add-word', payload),
  spellcheckDictionary: (op, word) => ipcRenderer.invoke('blackex:spellcheck:dictionary', { op, word }),
  onContextMenuSpellcheck: callback => {
    const listener = (_event, payload) => callback(payload)
    ipcRenderer.on('blackex:context-menu-spellcheck', listener)

    return () => ipcRenderer.removeListener('blackex:context-menu-spellcheck', listener)
  },
  saveImageBuffer: (data, ext, name) => ipcRenderer.invoke('blackex:saveImageBuffer', { data, ext, name }),
  capturePreview: payload => ipcRenderer.invoke('blackex:capturePreview', payload),
  savePastedText: text => ipcRenderer.invoke('blackex:savePastedText', { text }),
  saveClipboardImage: () => ipcRenderer.invoke('blackex:saveClipboardImage'),
  getPathForFile: file => {
    try {
      return webUtils.getPathForFile(file) || ''
    } catch {
      return ''
    }
  },
  normalizePreviewTarget: (target, baseDir, mode) =>
    ipcRenderer.invoke('blackex:normalizePreviewTarget', target, baseDir, mode),
  watchPreviewFile: url => ipcRenderer.invoke('blackex:watchPreviewFile', url),
  watchDirectory: dir => ipcRenderer.invoke('blackex:watchDirectory', dir),
  stopPreviewFileWatch: id => ipcRenderer.invoke('blackex:stopPreviewFileWatch', id),
  setActiveWork: payload => ipcRenderer.send('blackex:active-work', payload),
  scheduleStreamWorkWake: (token, delayMs) => ipcRenderer.send('blackex:stream-work-wake', { token, delayMs }),
  onStreamWorkWake: callback => {
    const listener = (_event, token) => callback(token)
    ipcRenderer.on('blackex:stream-work-ready', listener)

    return () => ipcRenderer.removeListener('blackex:stream-work-ready', listener)
  },
  setTitleBarTheme: payload => ipcRenderer.send('blackex:titlebar-theme', payload),
  setNativeTheme: mode => ipcRenderer.send('blackex:native-theme', mode),
  setTranslucency: payload => ipcRenderer.send('blackex:translucency', payload),
  setKeepAwake: mode => ipcRenderer.send('blackex:keep-awake', mode),
  // Once per computer, after a timed sleep interrupted a turn with keep-awake off.
  onKeepAwakeOffer: callback => {
    const listener = () => callback()
    ipcRenderer.on('blackex:keep-awake-offer', listener)

    return () => ipcRenderer.removeListener('blackex:keep-awake-offer', listener)
  },
  minimizeToTray: {
    get: () => ipcRenderer.invoke('blackex:minimize-to-tray:get'),
    set: on => ipcRenderer.invoke('blackex:minimize-to-tray:set', on),
    onChanged: callback => {
      const listener = (_event, status) => callback(status)
      ipcRenderer.on('blackex:minimize-to-tray:changed', listener)

      return () => ipcRenderer.removeListener('blackex:minimize-to-tray:changed', listener)
    }
  },
  gatewayService: {
    get: () => ipcRenderer.invoke('blackex:gateway-service:get'),
    set: enabled => ipcRenderer.invoke('blackex:gateway-service:set', enabled),
    onChanged: callback => {
      const listener = (_event: unknown, status: GatewayServiceStatus) => callback(status)
      ipcRenderer.on('blackex:gateway-service:changed', listener)

      return () => ipcRenderer.removeListener('blackex:gateway-service:changed', listener)
    }
  } satisfies GatewayServiceBridge,
  setDisableF12: blocked => ipcRenderer.send('blackex:devtools:disable-f12', blocked),
  setF12ShortcutActive: active => ipcRenderer.send('blackex:f12ShortcutActive', Boolean(active)),
  onF12Shortcut: callback => {
    const listener = (_event, input) => callback(input)
    ipcRenderer.on('blackex:f12-shortcut', listener)

    return () => ipcRenderer.removeListener('blackex:f12-shortcut', listener)
  },
  setArchiveUndoShortcutActive: active => ipcRenderer.send('blackex:archiveUndoShortcutActive', Boolean(active)),
  onUndoShortcut: callback => {
    const listener = (_event: Electron.IpcRendererEvent, source?: 'menu') => callback(source)
    ipcRenderer.on('blackex:undo-shortcut', listener)

    return () => ipcRenderer.removeListener('blackex:undo-shortcut', listener)
  },
  setPreviewShortcutActive: active => ipcRenderer.send('blackex:previewShortcutActive', Boolean(active)),
  setPreviewGuestHidden: (webContentsId, hidden) =>
    ipcRenderer.send('blackex:preview-guest-hidden', { webContentsId, hidden: Boolean(hidden) }),
  beginPreviewGuestActivity: webContentsId => ipcRenderer.invoke('blackex:preview-guest-activity:begin', webContentsId),
  endPreviewGuestActivity: token => ipcRenderer.invoke('blackex:preview-guest-activity:end', token),
  executePreviewGuestScript: (token, code) => ipcRenderer.invoke('blackex:preview-guest-activity:script', token, code),
  syncPreviewSignins: request => ipcRenderer.invoke('blackex:preview-signins:sync', request),
  migratePreviewSigninsForProfile: (request: { oldProfile: string; newProfile: string }) =>
    ipcRenderer.invoke('blackex:preview-signins:profile-renamed', request),
  dropPreviewSigninsForProfile: (request: { profile: string }) =>
    ipcRenderer.invoke('blackex:preview-signins:profile-deleted', request),
  openExternal: url => ipcRenderer.invoke('blackex:openExternal', url),
  freeTierChallenge: {
    // Load the account service's challenge page in a hidden window (revealed
    // only if the page asks for the human). Resolves with how it ended.
    run: request => ipcRenderer.invoke('blackex:freeTierChallenge:run', request)
  },
  mcpOauth: {
    // One-shot loopback listener for MCP OAuth against remote backends: bind
    // on this machine, hand redirectUri to mcp.servers.oauth.start, then wait
    // for the provider redirect and relay code/state via oauth.callback.
    listen: () => ipcRenderer.invoke('blackex:mcp-oauth:listen'),
    wait: (id, timeoutMs) => ipcRenderer.invoke('blackex:mcp-oauth:wait', id, timeoutMs),
    cancel: id => ipcRenderer.invoke('blackex:mcp-oauth:cancel', id)
  },
  openPreviewInBrowser: url => ipcRenderer.invoke('blackex:openPreviewInBrowser', url),
  reachPreviewUrl: url => ipcRenderer.invoke('blackex:preview:reach', url),
  getConnectionTarget: profile => ipcRenderer.invoke('blackex:connection:target', profile),
  setActiveConnectionRoute: route => ipcRenderer.send('blackex:connection:active-route', route),
  fetchLinkTitle: url => ipcRenderer.invoke('blackex:fetchLinkTitle', url),
  resolveFavicon: url => ipcRenderer.invoke('blackex:resolveFavicon', url),
  sanitizeWorkspaceCwd: cwd => ipcRenderer.invoke('blackex:workspace:sanitize', cwd),
  settings: {
    getDefaultProjectDir: () => ipcRenderer.invoke('blackex:setting:defaultProjectDir:get'),
    setDefaultProjectDir: dir => ipcRenderer.invoke('blackex:setting:defaultProjectDir:set', dir),
    pickDefaultProjectDir: () => ipcRenderer.invoke('blackex:setting:defaultProjectDir:pick')
  },
  preparedSubmissions: {
    read: () => ipcRenderer.invoke('blackex:prepared-submissions:read'),
    update: (key, entry) => ipcRenderer.invoke('blackex:prepared-submissions:update', key, entry),
    compareAndSet: (key, expected, entry) =>
      ipcRenderer.invoke('blackex:prepared-submissions:compare-and-set', key, expected, entry)
  },
  zoom: {
    // Current zoom of this window, as { level, percent }.
    get: () => ipcRenderer.invoke('blackex:zoom:get'),
    // Synchronous zoom factor (1 = 100%). Coordinate math needs it in the
    // same tick as the event it converts, so no IPC round-trip here.
    factor: () => webFrame.getZoomFactor(),
    setPercent: percent => ipcRenderer.send('blackex:zoom:set-percent', percent),
    // Fires on every zoom change, including the Ctrl/Cmd +/-/0 shortcuts,
    // so the settings UI can stay in sync with the keyboard.
    onChanged: callback => {
      const listener = (_event, payload) => callback(payload)
      ipcRenderer.on('blackex:zoom:changed', listener)

      return () => ipcRenderer.removeListener('blackex:zoom:changed', listener)
    }
  },
  revealLogs: () => ipcRenderer.invoke('blackex:logs:reveal'),
  takeCrashRecoveryNotices: () => ipcRenderer.invoke('blackex:crash-notice:take'),
  getRecentLogs: () => ipcRenderer.invoke('blackex:logs:recent'),
  // Fire-and-forget: persists a renderer error-boundary catch (with component
  // stack) to desktop.log so crashes survive the window (#79428).
  reportRendererError: report => ipcRenderer.send('blackex:logs:renderer-error', report),
  logLine: (line: string): void => ipcRenderer.send('blackex:logs:renderer-line', line),
  readDir: dirPath => ipcRenderer.invoke('blackex:fs:readDir', dirPath),
  gitRoot: startPath => ipcRenderer.invoke('blackex:fs:gitRoot', startPath),
  revealPath: targetPath => ipcRenderer.invoke('blackex:fs:reveal', targetPath),
  openDir: dirPath => ipcRenderer.invoke('blackex:fs:openDir', dirPath),
  desktopPluginsRoot: () => ipcRenderer.invoke('blackex:fs:desktopPluginsRoot'),
  reconcileDesktopPlugins: async () => (await ipcRenderer.invoke('blackex:fs:reconcileDesktopPlugins')).published,
  reconcileDesktopPluginsReport: () => ipcRenderer.invoke('blackex:fs:reconcileDesktopPlugins'),
  adoptDesktopHalf: payload => ipcRenderer.invoke('blackex:fs:adoptDesktopHalf', payload),
  logsRoot: (profile?: string) => ipcRenderer.invoke('blackex:fs:logsRoot', profile),
  renamePath: (targetPath, newName) => ipcRenderer.invoke('blackex:fs:rename', targetPath, newName),
  writeTextFile: (filePath, content) => ipcRenderer.invoke('blackex:fs:writeText', filePath, content),
  trashPath: targetPath => ipcRenderer.invoke('blackex:fs:trash', targetPath),
  pluginFiles: {
    request: (pluginId, labels) => ipcRenderer.invoke('blackex:pluginFiles:request', pluginId, labels),
    grants: pluginId => ipcRenderer.invoke('blackex:pluginFiles:grants', pluginId),
    revoke: (pluginId, folderId) => ipcRenderer.invoke('blackex:pluginFiles:revoke', pluginId, folderId),
    op: (pluginId, request) => ipcRenderer.invoke('blackex:pluginFiles:op', pluginId, request),
    onChanged: callback => {
      const listener = (_event, change) => callback(change)
      ipcRenderer.on('blackex:pluginFiles:changed', listener)

      return () => ipcRenderer.removeListener('blackex:pluginFiles:changed', listener)
    }
  },
  git: {
    worktreeList: repoPath => ipcRenderer.invoke('blackex:git:worktreeList', repoPath),
    worktreeAdd: (repoPath, options) => ipcRenderer.invoke('blackex:git:worktreeAdd', repoPath, options),
    worktreeRemove: (repoPath, worktreePath, options) =>
      ipcRenderer.invoke('blackex:git:worktreeRemove', repoPath, worktreePath, options),
    branchSwitch: (repoPath, branch) => ipcRenderer.invoke('blackex:git:branchSwitch', repoPath, branch),
    branchList: repoPath => ipcRenderer.invoke('blackex:git:branchList', repoPath),
    baseBranchList: repoPath => ipcRenderer.invoke('blackex:git:baseBranchList', repoPath),
    repoStatus: repoPath => ipcRenderer.invoke('blackex:git:repoStatus', repoPath),
    fileDiff: (repoPath, filePath) => ipcRenderer.invoke('blackex:git:fileDiff', repoPath, filePath),
    scanRepos: (roots, options) => ipcRenderer.invoke('blackex:git:scanRepos', roots, options),
    review: {
      list: (repoPath, scope, baseRef) => ipcRenderer.invoke('blackex:git:review:list', repoPath, scope, baseRef),
      diff: (repoPath, filePath, scope, baseRef, staged) =>
        ipcRenderer.invoke('blackex:git:review:diff', repoPath, filePath, scope, baseRef, staged),
      stage: (repoPath, filePath) => ipcRenderer.invoke('blackex:git:review:stage', repoPath, filePath),
      unstage: (repoPath, filePath) => ipcRenderer.invoke('blackex:git:review:unstage', repoPath, filePath),
      revert: (repoPath, filePath) => ipcRenderer.invoke('blackex:git:review:revert', repoPath, filePath),
      revParse: (repoPath, ref) => ipcRenderer.invoke('blackex:git:review:revParse', repoPath, ref),
      commit: (repoPath, message, push) => ipcRenderer.invoke('blackex:git:review:commit', repoPath, message, push),
      commitContext: repoPath => ipcRenderer.invoke('blackex:git:review:commitContext', repoPath),
      push: repoPath => ipcRenderer.invoke('blackex:git:review:push', repoPath),
      shipInfo: repoPath => ipcRenderer.invoke('blackex:git:review:shipInfo', repoPath),
      prList: (repoPath, branches, numbers) =>
        ipcRenderer.invoke('blackex:git:review:prList', repoPath, branches, numbers),
      createPr: repoPath => ipcRenderer.invoke('blackex:git:review:createPr', repoPath)
    }
  },
  terminal: {
    attach: id => ipcRenderer.invoke('blackex:terminal:attach', id),
    cwd: id => ipcRenderer.invoke('blackex:terminal:cwd', id),
    dispose: id => ipcRenderer.invoke('blackex:terminal:dispose', id),
    resize: (id, size) => ipcRenderer.invoke('blackex:terminal:resize', id, size),
    start: options => ipcRenderer.invoke('blackex:terminal:start', options),
    write: (id, data) => ipcRenderer.invoke('blackex:terminal:write', id, data),
    onData: (id, callback) => {
      const channel = `blackex:terminal:${id}:data`
      const listener = (_event, payload) => callback(payload)
      ipcRenderer.on(channel, listener)

      return () => ipcRenderer.removeListener(channel, listener)
    },
    onExit: (id, callback) => {
      const channel = `blackex:terminal:${id}:exit`
      const listener = (_event, payload) => callback(payload)
      ipcRenderer.on(channel, listener)

      return () => ipcRenderer.removeListener(channel, listener)
    }
  },
  userDevice: {
    ...(launchFlags?.remoteOnlyBackend === true
      ? {
          ripgrep: (action: string) => ipcRenderer.invoke('blackex:light-ripgrep', action),
          tools: (action: string) => ipcRenderer.invoke('blackex:light-tools', action)
        }
      : {}),
    state: () => ipcRenderer.invoke('blackex:user-device:state'),
    setMode: (...args) => ipcRenderer.invoke('blackex:user-device:set-mode', ...args),
    forgetAgent: (agent, renamedTo) => ipcRenderer.invoke('blackex:user-device:forget-agent', agent, renamedTo),
    authorize: (params, agent, consented) =>
      ipcRenderer.invoke('blackex:user-device:authorize', params, agent, consented === true),
    exec: (params, agent) => ipcRenderer.invoke('blackex:user-device:exec', params, agent),
    cancel: (params, agent) => ipcRenderer.invoke('blackex:user-device:cancel', params, agent),
    release: (params, agent) => ipcRenderer.invoke('blackex:user-device:release', params, agent),
    onChanged: callback => {
      const listener = (_event, payload) => callback(payload)
      ipcRenderer.on('blackex:user-device:changed', listener)

      return () => ipcRenderer.removeListener('blackex:user-device:changed', listener)
    }
  } satisfies UserDeviceBridge,
  onClosePreviewRequested: callback => {
    const listener = () => callback()
    ipcRenderer.on('blackex:close-preview-requested', listener)

    return () => ipcRenderer.removeListener('blackex:close-preview-requested', listener)
  },
  onPreviewNav: callback => {
    const listener = (_event, command, requestId?: unknown) => {
      const claimed = callback(command) === true

      if (typeof requestId === 'number') {
        ipcRenderer.send('blackex:preview-nav-result', requestId, claimed)
      }
    }

    ipcRenderer.on('blackex:preview-nav', listener)

    return () => ipcRenderer.removeListener('blackex:preview-nav', listener)
  },
  onOpenFolderRequested: callback => {
    const listener = () => callback()
    ipcRenderer.on('blackex:open-folder-requested', listener)

    return () => ipcRenderer.removeListener('blackex:open-folder-requested', listener)
  },
  onOpenUpdatesRequested: callback => {
    const listener = () => callback()
    ipcRenderer.on('blackex:open-updates', listener)

    return () => ipcRenderer.removeListener('blackex:open-updates', listener)
  },
  onDeepLink: callback => {
    const listener = (_event, payload) => callback(payload)
    ipcRenderer.on('blackex:deep-link', listener)

    return () => ipcRenderer.removeListener('blackex:deep-link', listener)
  },
  signalDeepLinkReady: () => ipcRenderer.invoke('blackex:deep-link-ready'),
  // A pop-out's Sign in to Nous: the main window runs it (electron/cloud-signin-window.ts).
  requestCloudSignIn: () => ipcRenderer.send('blackex:cloud-signin:request'),
  takeCloudSignInRequest: () => ipcRenderer.invoke('blackex:cloud-signin:take'),
  onCloudSignInRequested: callback => {
    const listener = () => callback()
    ipcRenderer.on('blackex:cloud-signin:start', listener)

    return () => ipcRenderer.removeListener('blackex:cloud-signin:start', listener)
  },
  // The main window's sign-in succeeded: every window hears it (a parked Cloud machine redials).
  cloudSignInDone: () => ipcRenderer.send('blackex:cloud-signin:done'),
  onCloudSignedIn: callback => {
    const listener = () => callback()
    ipcRenderer.on('blackex:cloud-signin:signed-in', listener)

    return () => ipcRenderer.removeListener('blackex:cloud-signin:signed-in', listener)
  },
  probePluginRepo: payload => ipcRenderer.invoke('blackex:plugin:probe', payload),
  installDesktopPlugin: payload => ipcRenderer.invoke('blackex:plugin:installDesktop', payload),
  removeDesktopPlugin: payload => ipcRenderer.invoke('blackex:plugin:removeDesktop', payload),
  onWindowStateChanged: callback => {
    const listener = (_event, payload) => callback(payload)
    ipcRenderer.on('blackex:window-state-changed', listener)

    return () => ipcRenderer.removeListener('blackex:window-state-changed', listener)
  },
  onFocusSession: callback => {
    const listener = (_event, sessionId) => callback(sessionId)
    ipcRenderer.on('blackex:focus-session', listener)

    return () => ipcRenderer.removeListener('blackex:focus-session', listener)
  },
  onNotificationAction: callback => {
    const listener = (_event, payload) => callback(payload)
    ipcRenderer.on('blackex:notification-action', listener)

    return () => ipcRenderer.removeListener('blackex:notification-action', listener)
  },
  onNotificationActivate: callback => {
    const listener = (_event, payload) => callback(payload)
    ipcRenderer.on('blackex:notification-activate', listener)

    return () => ipcRenderer.removeListener('blackex:notification-activate', listener)
  },
  onExternalOpenFailed: callback => {
    const listener = (_event, payload) => callback(payload)
    ipcRenderer.on('blackex:external-open-failed', listener)

    return () => ipcRenderer.removeListener('blackex:external-open-failed', listener)
  },
  onPreviewFileChanged: callback => {
    const listener = (_event, payload) => callback(payload)
    ipcRenderer.on('blackex:preview-file-changed', listener)

    return () => ipcRenderer.removeListener('blackex:preview-file-changed', listener)
  },
  onBackendExit: callback => {
    const listener = (_event, payload) => callback(payload)
    ipcRenderer.on('blackex:backend-exit', listener)

    return () => ipcRenderer.removeListener('blackex:backend-exit', listener)
  },
  // Soft gateway-mode apply finished tearing down the primary backend. Renderer
  // should wipe session lists + re-dial without a window reload. `detail.profile`
  // names the one profile whose route moved (a plugin's setProfileBackend).
  onConnectionApplied: callback => {
    const listener = (_event, detail) => callback(detail && typeof detail === 'object' ? detail : {})
    ipcRenderer.on('blackex:connection:applied', listener)

    return () => ipcRenderer.removeListener('blackex:connection:applied', listener)
  },
  onPowerResume: callback => {
    const listener = () => callback()
    ipcRenderer.on('blackex:power-resume', listener)

    return () => ipcRenderer.removeListener('blackex:power-resume', listener)
  },
  // AC ↔ battery transitions; renderers slow their backstop polls on battery.
  getOnBattery: () => ipcRenderer.invoke('blackex:power-battery:get'),
  onBatteryChanged: callback => {
    const listener = (_event, onBattery) => callback(Boolean(onBattery))
    ipcRenderer.on('blackex:power-battery', listener)

    return () => ipcRenderer.removeListener('blackex:power-battery', listener)
  },
  // Whether the user is at this computer, by the OS idle clock where one is trustworthy.
  presence: {
    get: () => ipcRenderer.invoke('blackex:presence:get'),
    onChange: callback => {
      const listener = (_event, snapshot) => callback(snapshot)
      ipcRenderer.on('blackex:presence', listener)

      return () => ipcRenderer.removeListener('blackex:presence', listener)
    }
  },
  onBootProgress: callback => {
    const listener = (_event, payload) => callback(payload)
    ipcRenderer.on('blackex:boot-progress', listener)

    return () => ipcRenderer.removeListener('blackex:boot-progress', listener)
  },
  // First-launch bootstrap progress -- emitted by the install.ps1 stage
  // runner in main.ts (apps/desktop/electron/bootstrap-runner.ts).
  // Renderer's install overlay subscribes to live events and queries the
  // current snapshot via getBootstrapState() to recover after a devtools
  // reload mid-bootstrap.
  getBootstrapState: () => ipcRenderer.invoke('blackex:bootstrap:get'),
  probeLocalBackend: () => ipcRenderer.invoke('blackex:local-backend:probe'),
  continueBootstrapLocal: () => ipcRenderer.invoke('blackex:bootstrap:continue-local'),
  recycleBackend: profile => ipcRenderer.invoke('blackex:backend:recycle', profile),
  resetBootstrap: () => ipcRenderer.invoke('blackex:bootstrap:reset'),
  updateHold: {
    recheck: () => ipcRenderer.invoke('blackex:update-hold:recheck'),
    quit: () => ipcRenderer.invoke('blackex:update-hold:quit'),
    startAnyway: (request: { holdId: string; confirmed: true }) =>
      ipcRenderer.invoke('blackex:update-hold:start-anyway', request)
  },
  repairBootstrap: () => ipcRenderer.invoke('blackex:bootstrap:repair'),
  cancelBootstrap: () => ipcRenderer.invoke('blackex:bootstrap:cancel'),
  onBootstrapEvent: callback => {
    const listener = (_event, payload) => callback(payload)
    ipcRenderer.on('blackex:bootstrap:event', listener)

    return () => ipcRenderer.removeListener('blackex:bootstrap:event', listener)
  },
  getVersion: (scope?: { connectionId?: string; profile?: string }) => ipcRenderer.invoke('blackex:version', scope),
  relaunchApp: () => ipcRenderer.invoke('blackex:app:relaunch'),
  getMachineProfile: () => ipcRenderer.invoke('blackex:machine:profile'),
  getRemoteDisplayReason: () => ipcRenderer.invoke('blackex:get-remote-display-reason'),
  uninstall: {
    summary: () => ipcRenderer.invoke('blackex:uninstall:summary'),
    run: mode => ipcRenderer.invoke('blackex:uninstall:run', { mode }),
    openAppsSettings: () => ipcRenderer.invoke('blackex:uninstall:openAppsSettings')
  },
  updates: {
    check: opts => ipcRenderer.invoke('blackex:updates:check', opts),
    apply: opts => ipcRenderer.invoke('blackex:updates:apply', opts),
    setChannel: name => ipcRenderer.invoke('blackex:updates:channel:set', name),
    getPrestage: () => ipcRenderer.invoke('blackex:updates:prestage:get'),
    setPrestage: enabled => ipcRenderer.invoke('blackex:updates:prestage:set', enabled),
    onStatus: callback => {
      const listener = (_event, payload) => callback(payload)
      ipcRenderer.on('blackex:updates:status', listener)

      return () => ipcRenderer.removeListener('blackex:updates:status', listener)
    },
    onProgress: callback => {
      const listener = (_event, payload) => callback(payload)
      ipcRenderer.on('blackex:updates:progress', listener)

      return () => ipcRenderer.removeListener('blackex:updates:progress', listener)
    },
    takePendingRun: () => ipcRenderer.invoke('blackex:updates:metric:take'),
    ackPendingRun: sent => ipcRenderer.invoke('blackex:updates:metric:ack', sent),
    onPendingRun: callback => {
      const listener = () => callback()
      ipcRenderer.on('blackex:updates:metric:pending', listener)

      return () => ipcRenderer.removeListener('blackex:updates:metric:pending', listener)
    }
  },
  desktopMetrics: {
    setEnabled: (on, profile) => ipcRenderer.invoke('blackex:desktop-metrics:set-enabled', on, profile),
    takeRendererCrashes: () => ipcRenderer.invoke('blackex:desktop-metrics:crash:take'),
    ackRendererCrashes: sent => ipcRenderer.invoke('blackex:desktop-metrics:crash:ack', sent)
  },
  themes: {
    fetchMarketplace: id => ipcRenderer.invoke('blackex:vscode-theme:fetch', id),
    searchMarketplace: query => ipcRenderer.invoke('blackex:vscode-theme:search', query)
  },
  // Find-in-page (Ctrl/Cmd+F): delegates to Electron's
  // webContents.findInPage on the IPC sender's window so a Cmd+F pressed
  // in a secondary session window searches THAT window, not the primary.
  // `onFoundInPage` returns the unsubscribe fn; the renderer wires it via
  // `initFindInPageListener` in store/find-in-page.ts and tears it down
  // when the FindBar unmounts.
  findInPage: (query, options) => ipcRenderer.invoke('blackex:find-in-page', query, options),
  stopFindInPage: () => ipcRenderer.invoke('blackex:stop-find-in-page'),
  onFoundInPage: callback => {
    const listener = (_event, result) => callback(result)
    ipcRenderer.on('blackex:found-in-page', listener)

    return () => ipcRenderer.removeListener('blackex:found-in-page', listener)
  },
  // Main-process `before-input-event` forwards Ctrl/Cmd+F here so renderer
  // can open the FindBar even when the GTK compositor has already grabbed
  // the chord at the windowing layer (#81727).
  onOpenFindBarRequested: callback => {
    const listener = () => callback()
    ipcRenderer.on('blackex:open-find-bar', listener)

    return () => ipcRenderer.removeListener('blackex:open-find-bar', listener)
  }
})