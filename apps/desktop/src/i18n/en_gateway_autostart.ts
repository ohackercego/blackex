import type { GatewayAutostartCopy } from './types_gateway_autostart'

export const enGatewayAutostart: GatewayAutostartCopy = {
  sectionTitle: 'Startup',
  title: 'Run Blackex in the background at login',
  tooltip:
    'Routines and phone connections work without opening the app. If this is off, open Blackex after you log in to use them.',
  changeLater: 'You can change this anytime in Settings → Gateway.',
  infoLabel: 'About running Blackex in the background',
  status: {
    updating: 'Updating…',
    activeLaunchd: 'Active · macOS LaunchAgent',
    activeSystemd: 'Active · systemd user service',
    activeWindows: 'Active · Windows login startup',
    activeGeneric: 'Active · login service installed'
  },
  applyFailed: "Couldn't turn on running in the background. You can change this later in Settings.",
  loadFailed: "Couldn't read the background setting",
  saveFailed: "Couldn't change the background setting",
  unavailable: {
    managed: 'Your system configuration manages this, so Blackex cannot change it here.',
    aliasUnavailable:
      'Turn on the Blackex app execution alias in Windows Settings > Apps > Advanced app settings > App execution aliases, then try again.',
    container: 'Not available when Blackex runs in a container.',
    unsupported: "This computer can't run Blackex in the background at login."
  }
}
