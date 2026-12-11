# OpenAI submission preparation

## Version 2.0.0 preparation — METER Planning migration

Version 2.0.0 replaces the 16 METER v4 tools with `meter_status` and the METER Planning tools (see the [routing guide](../skills/meter/references/api-routing.md)). Campaign tools save state, so the manifest declares Read and Write capabilities and each tool's annotations follow its effect: read tools are read-only; create, calculate, duplicate and lock tools write; replacing or deleting campaign state is destructive; the audience segment export is destructive and open-world. The review cases, runbook and manifest are regenerated from `chatgpt-app-submission.json`; no live reviewer replay, MCP scan or portal import of 2.0.0 has been performed yet. The hosted MCP must serve the matching Planning tool list before resubmission.

## Resubmission preparation — 7 November 2026

OpenAI rejected the submitted 1.0.2 review on 6 November for test-case correctness and apparent digital commerce. Version 1.0.4 removes prices and transactional subscription guidance from the client and declares analytical existing-account access only. The canonical five positive and three negative cases now generate the reviewer runbook and package metadata; all campaign assumptions are explicit and New OTS fallback is conditional.

This is preparation, not a claim of reviewer readiness or resubmission. Direct owner-account MCP probes returned results for the original five positive cases and confirmed legacy date/audience sensitivity; they do not replace dedicated-reviewer OAuth or ChatGPT web/mobile replay. The hosted MCP also needs the corresponding neutral instruction/status/error release. Verify deployment, reviewer replay, current demo and portal scans before sending again. Earlier submission/status records below are historical and must not override the current portal.


METER uses one complete plugin submission for the shared ChatGPT/Codex directory. Upload the complete `meter-chatgpt-VERSION.zip` to the existing METER publisher draft. It contains `.codex-plugin/plugin.json`, `.mcp.json`, branding assets and the METER skill with its references and helpers. The public endpoint is `https://mcp.meter.ad/meter/mcp`. A separate development connection is not automatically replaced by a directory publication.

## Prepared files

- [Submission import JSON](../chatgpt-app-submission.json): proposed listing, safety annotations derived from each tool's effect with explanations, and the positive and negative scenarios. Use the portal's import if available, otherwise copy the corresponding fields. The JSON is a preparation artifact, not a submitted application.
- [OpenAI package](../plugins/meter/README.md): installable Codex package and shared instructions.
- [Technical verification](openai-verification.md): observed checks and limits.
- [Reviewer test and demo runbook](reviewer-test-runbook.md): the submission prompts, acceptance criteria and recording sequence; dedicated-account execution is still pending.
- [Review findings](openai-review-findings.md): server metadata and privacy review notes.

Build from reviewed source using `python3 scripts/build-openai-package.py`. Check reproducibility with `python3 scripts/build-openai-package.py --check`. Generate archives using `python3 scripts/package-releases.py --output-dir /absolute/path/outside-the-checkout --chatgpt-name EXISTING_PLUGIN_NAME`, then validate using `python3 scripts/validate-archives.py --output-dir /absolute/path/outside-the-checkout --chatgpt-name EXISTING_PLUGIN_NAME`. In the current portal, choose **Upload new version** on the existing METER plugin and upload the complete ChatGPT archive. The `openai-skills` archive is only a standalone skill; it does not deliver branding or MCP configuration.

Use the exact existing publisher plugin name shown by the portal when updating a migrated app; it may differ from `meter`. The ChatGPT archive preserves that name without changing the Codex marketplace identity. All other package contents are identical and verified. For a new plugin, the default name is `meter`.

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

The submitter needs Apps Management write access. Complete the portal's domain challenge at the exact generated `/.well-known/openai-apps-challenge` URL. Do not invent a challenge token or replace an existing token used by another listing. Then Scan Tools, reconcile the discovered names/annotations with the import JSON and rerun reviewer cases in ChatGPT.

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
