# TAPAS Growth Lab (draft)

Open Growth Lab in the private local UI. Refresh owned content reads the existing organic and publication diagnostic endpoints. Analyze imported evidence is an offline analysis request; it does not call a provider or store the imported dataset. Do not expose this unauthenticated MVP on the public internet.

The lab accepts up to 500 normalized JSON records from native exports or public YouTube Data API results. Each record must identify platform, source, account_id, post_id, format, title, traffic (organic/all/unknown), published_on and observed_on (YYYY-MM-DD). All records in one analysis must share the observation date. Optional metrics: views, impressions, clicks, reactions, comments, shares, watch_seconds, followers_gained; omit unavailable values. YouTube formats: long_video, short. LinkedIn formats: text, document, image, video, article. Sources: youtube_studio, youtube_data_api, linkedin_native_export. Supply only data you are entitled to use. Do not represent arbitrary uploaded data as verified platform evidence.

Example schema (not measured data):

```json
[{"platform":"youtube","source":"youtube_data_api","account_id":"CHANNEL_ID","post_id":"VIDEO_ID","format":"long_video","title":"ERP readiness","traffic":"all","published_on":"2026-12-10","observed_on":"2026-12-15","views":null}]
```

Cohort comparisons separate platform, age band, content format, source and traffic attribution. Outlier ratio requires five other comparable records and a nonzero median. Topic counts are frequencies in the imported titles, not demand. LinkedIn click and interaction rates are calculated only with complete denominators/numerators; generic click counts are not YouTube thumbnail CTR. A 14-day review calendar is advisory, not an automatically executing schedule.

Run `python -m unittest -v test_growth_lab` locally. Full integration tests, live permissions and deployment remain independent gates. No paid APIs, live publishing, or engagement automation added. Remaining competitive features: native experiment outcomes, search volume, automated competitor feeds, rendered short clips, actual opt-in distribution and release validation.

## Public-video research and experiment analysis
Research is off by default. Enable TAPAS_YOUTUBE_RESEARCH_ENABLED=true only after checking the existing YouTube project's quota, the configured Tapas channel identity and granted read scope. POST /api/organic-growth/research/youtube accepts video_ids (1–50), uses a single public metadata read and caps batches to one per UTC minute in SQLite. There is no background competitor crawling. Classify the returned format manually before using it in the lab. No search-volume estimates, private content or provider writes.
POST /api/organic-growth/experiment accepts variants with name, impressions and clicks. It reports descriptive CTR and Wilson 95% intervals with caveats about repeated viewers and comparable traffic; it does not perform native thumbnail rotation or declare a winner. Run python -m unittest -v test_growth_research. No live API calls were used in these tests.
