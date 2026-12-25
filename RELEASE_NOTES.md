## What's changed
- The address and the API key are tested when the integration is configured
- Home Assistant asks for a new API key when the saved one isn't accepted anymore
- An error is shown when an action, a button or an update fails
- Diagnostics can be downloaded, and system health shows if Pi-Hole can be reached
- Entities have categories, and the switch has a translated name
- The version sensors are disabled by default in new installations, the update entities show the same versions
- The integration has its own icon
- `pandas` and `aiofiles` are no longer needed
- Tests and type checks run before each release

## Breaking changes
- Requires Home Assistant 2026.3 or newer

## Bug fixes
- Host names without a dot, for example `pihole`, are accepted
- Each entity no longer logs in with a session of its own
- A failed update no longer removes the installed files, and the backup is saved as `pihole_v6.bak` in the configuration folder instead of in `custom_components`

## Known bugs
**None**
