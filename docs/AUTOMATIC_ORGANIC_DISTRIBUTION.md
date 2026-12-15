# Automatic organic distribution — draft / opt-in

This is an executor, not an engagement pod. The existing native publication scan (normally every 30 minutes when enabled) invokes the executor only for records verified as public and owned by the configured Tapas source account. YouTube uploads including Shorts use the same route. LinkedIn text cannot be uploaded to YouTube automatically.

Supported routes: YouTube -> LinkedIn personal profile, Threads and Facebook Page; LinkedIn personal profile -> Threads and Facebook Page. All targets are opt-in. The post is one source title plus the original canonical URL, not a promise of impressions or ranking. No reactions, comments, DMs, paid promotion, X writes or repeated boosting.

Private runtime configuration (not committed credentials):
- TAPAS_ORGANIC_GROWTH_ENABLED=true and PUBLICATION_DETECTION_ENABLED=true
- TAPAS_YOUTUBE_CHANNEL_ID and TAPAS_LINKEDIN_MEMBER_ID: exact authorized source IDs
- TAPAS_THREADS_ACCOUNT_ID and TAPAS_FACEBOOK_PAGE_ID: exact authorized destination IDs if selected
- TAPAS_AUTO_AMPLIFY_ENABLED=true
- TAPAS_AUTO_AMPLIFY_TARGETS=linkedin,threads,facebook (select only approved targets)
- TAPAS_AUTO_AMPLIFY_SINCE: explicit activation timestamp with timezone; no implicit backfill
- TAPAS_AUTO_AMPLIFY_DRY_RUN=true initially (default). Switch to false only after operator review of dry-run results and owner/scope confirmation. Existing AUTO_PUBLISH_ENABLED and AUTO_PUBLISH_DRY_RUN are also enforced before live writes.

Only items published after the activation timestamp and within 48 hours qualify. The dispatcher claims each source/target pair atomically in SQLite, caps actual dispatch attempts with uncertain or acknowledged outcomes at three per UTC day, and marks generated companion posts so they do not re-enter the workflow. Simulated entries can be reconsidered when live mode is enabled while still fresh. Blocked preflight checks can be reconsidered; ambiguous outcomes and interrupted sending records must be reconciled manually, never blindly replayed. No automated approval is granted to existing arbitrary publish queue items. Target scope, stored account and provider identity must match before any write.

Growth Lab shows dispatch status, simulation and provider acknowledgements. An acknowledgement is not proof of visibility, reach or traffic. Live OAuth identities, permissions, API quota, runtime config, scheduled polling and end-to-end integration still require verification. LinkedIn native detection requires separately granted read access. Website/newsletter publication and Shorts rendering are not executed by this change.

Offline unit test command: python -m unittest -v test_organic_dispatch. Full application integration and live testing were not performed in this patch. Do not deploy or enable live mode without review.
