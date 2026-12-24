# OpenAI submission preparation

## Version 2.0.0 preparation — METER Planning migration

Version 2.0.0 replaces the 16 v4 tools with `meter_status`, `meter_planning_connection` and 26 Planning operations in the [routing guide](../skills/meter/references/api-routing.md). Each user, including agency members and reviewers, needs an active paid Wallet subscription for the plugin and a separate personal connection. Check personal and work access separately. Personal access covers paid countries. Work access covers only paid countries also enabled for the team. Only METER administrators manage teams.

Universe requires both `dateFrom` and `dateTo` for OTS 1, OTS 2 and the city default. Use at most 90 calendar days inclusive, starting within the last 13 months (UTC). Paid access includes `long_period` by default. Campaign calculations end at least two UTC days before today.

The manifest declares Read and Write. Three campaign writes can clear results and therefore carry a destructive warning. The connection tool also warns about replacing or revoking personal access. Each change requires a preview and explicit approval in chat. Separate confirmation depends on the action and arguments. No tool delivers audiences to third parties or manages teams. The review cases feed both the generated runbook and the OpenAI manifest. A matching hosted catalog, dedicated reviewer replay, MCP scan and portal import still require separate verification.

Before submitting, sign in as the dedicated reviewer and verify an active METER Plugin subscription, a personal Planning connection and effective Uzbekistan access. Replay the [review cases](reviewer-test-runbook.md) in ChatGPT on web and mobile. Run Scan Tools with that account, then compare the imported tools, annotations, metadata and skills with the package and the reviewer’s permissions. Check that the demo is current and accessible. Record results separately. A publisher account or a local fixture cannot establish reviewer access.

Merge the client into `main` only after the live MCP has switched to the Planning catalog. Confirm the switch using authorized discovery. Preparing archives or merging the client authorizes neither submission nor publication.

For ChatGPT review, compare discovery with the signed-in account's existing permissions. Without a paid subscription only `meter_status` is available. When enabled for a paid account, `meter_planning_connection` lets the user manage their own connection in chat. Refresh the tool list after connecting. With connection management enabled, expect up to 16 tools in read mode. With a ready profile, an effective country, campaign writes and full tool permissions, expect 25 tools without optional features or 28 tools with `conversion` and `generate`. Restricted accounts can expose fewer tools. Never expand production permissions to match the manifest. Use synthetic fixtures for missing combinations and record those checks separately.

## Resubmission preparation — 7 November 2026

OpenAI rejected the submitted 1.0.2 review on 6 November for test-case correctness and apparent digital commerce. Version 1.0.4 removes prices and transactional subscription guidance from the client and declares analytical existing-account access only. The canonical five positive and three negative cases now generate the reviewer runbook and package metadata; all campaign assumptions are explicit and New OTS fallback is conditional.

This is preparation, not a claim of reviewer readiness or resubmission. Direct owner-account MCP probes returned results for the original five positive cases and confirmed legacy date/audience sensitivity; they do not replace dedicated-reviewer OAuth or ChatGPT web/mobile replay. The hosted MCP also needs the corresponding neutral instruction/status/error release. Verify deployment, reviewer replay, current demo and portal scans before sending again. Earlier submission/status records below are historical and must not override the current portal.


METER uses one complete plugin submission for the shared ChatGPT/Codex directory. Upload the complete `meter-chatgpt-VERSION.zip` as a new version of the published METER listing (`meter-openai`). Its root `plugin.json` and `mcp.json` use Agent Plugins 1.0. The archive also includes compatible `.codex-plugin/plugin.json` and `.mcp.json` files, branding assets and the METER skill with its references and helpers. The public endpoint is `https://mcp.meter.ad/meter/mcp`. A separate development connection is not automatically replaced by a directory publication.

## Prepared files

- [Submission import JSON](../chatgpt-app-submission.json) contains the listing, tool annotations with explanations and positive and negative scenarios. Use the portal import when available.
- [OpenAI package](../plugins/meter/README.md): installable Codex package and shared instructions.
- [Technical verification](openai-verification.md): observed checks and limits.
- [Reviewer test and demo runbook](reviewer-test-runbook.md): the submission prompts, acceptance criteria and recording sequence; dedicated-account execution is still pending.
- [Review findings](openai-review-findings.md): server metadata and privacy review notes.

Run `python3 scripts/build-openai-package.py` to regenerate the runbook and package. Use `python3 scripts/build-openai-package.py --check` to check both without writing. Generate archives with `python3 scripts/package-releases.py --output-dir /absolute/path/outside-the-checkout --chatgpt-name EXISTING_PLUGIN_NAME`, then verify with `python3 scripts/validate-archives.py --output-dir /absolute/path/outside-the-checkout --chatgpt-name EXISTING_PLUGIN_NAME`. When authorized for submission, use the full ChatGPT archive for the existing plugin. The standalone skill omits branding and connection configuration.

Use the exact existing publisher plugin name shown by the portal when updating a migrated app; it may differ from `meter`. The ChatGPT archive preserves that name without changing the Codex marketplace identity. The default name for the ChatGPT archive is `meter-openai`. Both manifest formats carry the same identity, listing, test cases and publication metadata. The Codex package retains the name `meter`. Never ship app bindings or reviewer credentials in the public upload.

The generated manifest includes descriptions, logo/composer icon, four listing URLs and the positive and negative review scenarios. Review scenarios are instructions, not passed test evidence. The publisher identity comes from the verified identity selected in OpenAI. Preserve existing country targeting, OAuth registration and domain verification. Check **Metadata & Skills** and **MCPs** after importing; uploading a package does not establish that either set of checks passed. Reviewer credentials and the demo URL remain in the secure portal and must not be embedded in the package.

## Portal field guide

| Field | Prepared value or next action |
| --- | --- |
| Name | METER |
| Category | Business / Data & Analytics, according to the portal taxonomy |
| Subtitle | OOH audience and planning |
| Website | https://meter.ad |
| Logo | assets/meter-logo-square.png |
| MCP server URL | https://mcp.meter.ad/meter/mcp |
| Authentication | OAuth authorization code with PKCE S256; discovery metadata under the MCP URL's path |
| Starter prompts | Inventory lookup; OTS and Reach for selected surfaces; address programs from validated results |
| Publisher | Verified business identity GEOMOTIVE selected in the owning OpenAI organization |
| Support | https://meter.ad, which publishes hello@meter.ad |
| Privacy | https://meter.ad/privacy-policy; confirm that the policy covers the MCP integration |
| Terms | https://meter.ad/terms-of-service?lang=en — published, verified against the approved English text and saved in the draft on 8 September 2026 |
| Availability | Select only supported business regions; inventory geography and listing availability are distinct |
| Reviewer account | Dedicated demo account with sample data only; include login URL, tenant/workspace, username, password and steps in the private portal field. No real user account, production customer data, MFA, email/SMS verification or private-network dependency. |
| Demo recording | Required by the current form; provide a reviewer-accessible video of the plugin functioning in Developer Mode |

The submitter needs Apps Management write access. Complete the portal's domain challenge at the exact generated `/.well-known/openai-apps-challenge` URL. Do not invent a challenge token or replace an existing token used by another listing. For an authorized submission, run Scan Tools and compare the visible subset and annotations against the import JSON for that account's access. Record any untested methods and rerun applicable reviewer cases in ChatGPT.

Submit only after server review findings and client tests are resolved. A package validation pass does not establish reviewer account readiness, OAuth interoperability on every client, legal readiness, submission or approval. After approval, publication is a separate action in the portal.

Version 0.2.1 corrects the upload packaging and a documentation link; hosted tools and calculation instructions are unchanged. Version 0.2.2 adds the corrected calculation and reporting instructions: explicit legacy audience gender, same-method recovery, preserved campaign controls, clear projected metrics, and inventory availability warnings. Version 0.3.0 adds Wallet subscription onboarding and pricing disclosures. For a new upload, build archives from the reviewed version intended for submission, including its current skills and helpers. Earlier release assets are retained unchanged. A package release does not update an existing portal upload or establish that live client replay passed.

## Historical preparation — September 2026

The following records describe the previous form-based portal. Since October 2026 the portal accepts a complete plugin ZIP; the former skills-only upload procedure does not describe the current submission flow. These records are not a claim about current approval or publication.

On 8 September 2026 a draft was created in the publisher's OpenAI organization using its verified business identity. The portal completed OAuth, discovered all 16 public methods and confirmed **Domain verified** for the public MCP host. Listing text, all 48 annotation justifications, three starter prompts, five positive test cases, three negative test cases and release notes were saved.

The publisher approved and published the GEOMOTIVE LTD service terms on 8 September 2026. The public English text was checked against the approved edition: all 59 clauses match. The terms URL above was saved in the OpenAI draft and remained present after reloading the form.

The directory and composer icons were uploaded, and their light/dark previews persisted after reloading the form. The portal accepted the corrected skill archive with `SKILL.md` at the root and started its safety/security scan. It reports that scanning may take up to two hours; acceptance of the upload is not a passed scan. The uploaded archive SHA-256 is `1da3ac3a4689595fed1cbf0b0d5d0fdcbe52db14705891ff6d117667a2da0b9e`. Its instructions are unchanged; the performance reference now links to the public verification report by HTTPS so the skill remains standalone. The archive is byte-identical to the generated skill source, and all relative links are checked inside each archive.

On the latest visit, the Submit page showed all policy declarations already checked; this continuation did not change them. The form explicitly blocks **Submit for Review** because **Demo recording URL is required** and **Test credentials is required**. These form checks do not establish that all substantive review requirements are met. Approval of METER's service terms is separate from agreement with directory terms.

Confirmation of privacy-policy coverage, dedicated reviewer access with sample data, a demo recording, and execution of the reviewer scenarios on the supported ChatGPT/Codex surfaces remain outstanding. All supplied cases must also be run with the dedicated reviewer account. Prepared test cases and native-client checks using the owner's account are not evidence of reviewer readiness.

The public privacy page was rechecked on 8 September: it still identifies METER IT LLC as controller and describes website, contact and service data. It does not explicitly describe the MCP integration's OAuth account information, tool inputs/results or their exchange with the selected AI client. Explain the applicable roles of METER IT LLC and GEOMOTIVE LTD and publish accurate service-specific information before review; this repository does not infer controller roles or make retention or data-use commitments on the publisher's behalf.

At the historical September checkpoint, no official OpenAI application had been submitted. Reviewer credentials and permissions had not been changed. The service remains protected by OAuth and existing METER access controls.

## Official references

- [Submit plugins](https://developers.openai.com/plugins/deploy/submission)
- [Migrate a Claude plugin](https://developers.openai.com/plugins/guides/submit-claude-plugin)
- [Authentication requirements](https://developers.openai.com/plugins/build/auth)
- [MCP review requirements](https://developers.openai.com/plugins/deploy/app-review)
