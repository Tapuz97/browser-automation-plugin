# Browser Automation

Browser Automation combines [OpenAI’s Playwright skill](https://github.com/openai/skills/tree/main/skills/.curated/playwright) with Microsoft’s [CLI](https://github.com/microsoft/playwright-cli) and [MCP server](https://github.com/microsoft/playwright-mcp). Tapuz97 maintains this independent package for the **10x-development** marketplace.

## Use the plugin

Install **Browser Automation** from the marketplace. The plugin requires Node.js with npm and npx, plus Google Chrome. The MCP server launches Chrome headlessly. The first run needs network access to download the pinned packages. If you already configured a separate Playwright server, choose one configuration to avoid duplicate tools.

Try asking “Open my local app, capture a desktop and mobile screenshot, and report failed requests.” The CLI wrapper needs Bash. The [skill](skills/playwright/SKILL.md) also provides a Windows command for systems without Bash.

## Maintain the package

[Refresh creator releases](.github/workflows/refresh.yml) checks the curated Playwright skill and both Microsoft packages daily at 04:23 UTC. You can also run it manually on main from GitHub Actions. The workflow checks source identity, license and package metadata, updates [upstream.json](upstream.json), increments both plugin patch versions on change, and pushes validated updates to main. If the license or expected wrapper format changes, review the source before adjusting the sync script.

[Validate Browser Automation](.github/workflows/validate.yml) checks pushes and pull requests. Run these commands at the repository root with Python 3, PyYAML and Bash. The sync step also needs an authenticated GitHub CLI and network access.

    python scripts/sync.py
    python scripts/check.py
    bash -n skills/playwright/scripts/playwright_cli.sh

These checks validate the package without installing the plugin or launching a browser. See [attribution](ATTRIBUTION.md), the [Apache 2.0 license](skills/playwright/LICENSE.txt) and [Microsoft notice](skills/playwright/NOTICE.txt).

## Update verification

Every daily or manual main-branch refresh verifies npm archives against their SHA-512 metadata, checks the plugin files and asks each MCP server for its available tools. The runtime check runs on a disposable runner without write permission or persisted checkout credentials. A separate job regenerates any proposed changes and pushes to main only when the resulting Git tree matches the tested tree. When dependencies are current, the publish job is skipped. Inspect the refresh run in Actions if a license, upstream format or runtime changes.
