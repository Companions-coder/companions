# Optional Spider-Man activity overlay

This separate Windows build displays coding activity through the three Spider-Man suits. For the standalone desktop companion with the full cast, use `npm run package:win` instead.

## Build and connect

From the repository root, run `npm ci` and `npm run package:win:plugin`. The result is `dist/Spider-Companion-Plugin`. Keep that folder together, including the notices.

From the working project you want to connect, run the following command with the actual path to your bundle.

```powershell
node "C:/path/to/Spider-Companion-Plugin/attach.mjs" opencode omp
```

Choose only the integrations you want. With no arguments the installer selects OpenCode and OMP. It writes the selected project-local files and points them at the installed bundle.

| Argument | Project file |
| --- | --- |
| `opencode` | `.opencode/plugins/spider-companion.js` |
| `omp` | `.omp/extensions/spider-companion.js` |
| `codex` | `.codex/hooks.json` |
| `claude` | `.claude/settings.local.json` |

Restart the selected tool. To launch the overlay manually, open `SpiderOverlayHost-win32-x64/SpiderOverlayHost.exe`. Use your coding tool’s own controls for approvals, answers and cancellation.

To disconnect, remove the generated plugin file or only the hook entries marked **Spider Companion local activity** for that integration. Keep unrelated settings intact.

Use **Ctrl+Alt+Shift+Space** or double-click the Spider Companion tray icon to toggle the overlay. **Alt+Shift+Space** stays available for the standalone desktop app.

## Local data

The bridge writes event types, activity categories, timestamps and hashed identifiers to a local inbox. OpenCode and OMP send heartbeats during activity. On Windows the Codex and Claude Code hooks also use process IDs and creation times. Prompts, credentials, tool arguments, results and transcripts stay in the coding tool. Event coverage depends on the host.

For another integration, see `hooks/bridge.cjs`. Use `envelope(source, event, session, { operation, worker, activity })` and `send(message)` with stable identifiers and matching start and end events. If the adapter monitors a connection, pass its ID as `connection` and call `pulse(source, connection)` at the bridge’s `connectionInterval`.

All rights to the depicted characters remain with their respective owners. See LICENSE and NOTICE.md in the bundle.
