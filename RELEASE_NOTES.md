## What's changed
- Only one instance of the integration can be configured
- Package requirements follow the versions that Home Assistant ships, as required by hassfest
- Entities show their values directly after start instead of after the next poll
- The device is named after the configured name of the instance
- Releases are created automatically when the hassfest pipeline is successful

## Breaking changes
**None**

## Bug fixes
- The integration could not be loaded in newer versions of Home Assistant, `async_timeout` is no longer included
- Devices are no longer duplicated when Home Assistant is restarted, old duplicates are removed
- The service `pihole_v6.disable` failed because the duration could not be sent to Pi-Hole
- Buttons stopped working when the session to Pi-Hole had expired
- An update was shown as available even if the installed version was newer
- A failed request to GitHub no longer makes the whole integration unavailable
- The release zip contained an extra folder, which put updates in the wrong place
- Translated names of sensors, buttons and updates are now shown, the translation keys did not match the code
- The Japanese translation was never loaded because the file was named `jp.json` instead of `ja.json`

## Known bugs
**None**
