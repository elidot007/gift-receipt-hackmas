# Gift Receipt

A new release arrives while the family is away. Which laptop can get the new package? Gift Receipt checks the last two complete public releases for the GitHub CLI and Zed, matches exact package labels to four machine types and notes missing evidence. It saves the manifest behind the decision. That matters when a site has a perfectly good attachment for a remote server but no matching desktop installer.

Run with Python 3.11 or newer inside a Sprites 2 Sprite. Use a dedicated read-only connection to api.github.com. Allow only GET requests for the releases of cli/cli and zed-industries/zed. Verify the identity, upstream and access policy in the Fly dashboard. No application secrets are needed. Nothing is installed.

Use `sprite-env connectors find api.github.com` inside the Sprite to check the connection. Set the local environment variable `GIFT_APPROVED_GATEWAY` to the exact `connector.gateway_base_url` of the reviewed connection, including any trailing slash. Do not put a credential in that variable or publish the discovery output. The program checks discovery on every pass and stops on a mismatch, ambiguous result, redirect or unavailable connector. See [Fly connector discovery](https://docs.fly.io/sprites/sprites-2/connectors).

```
python gift.py terminal
python gift.py editor
python audit.py receipts --transport sprite
```

Add --watch to recheck every six hours. The default is one pass. Files under receipts are written atomically. A read error exits with code 2 in one-pass mode and leaves the last receipt in place. A listed package is evidence about a file name only. Inspect the publisher's release page before using any software.

For comparison outside Sprites, run both gift.py commands with `--transport public`. These requests go directly to GitHub and are stored separately from Connector runs. Then run `python audit.py receipts --transport public`. The cross-check uses a second, explicit list of expected names for these projects. A change in naming will require human review. A local receipt check cannot prove deployment. Keep an independent execution record in the Sprite.

OpenAI Codex assisted with research, design, implementation and testing. No generated release data.
