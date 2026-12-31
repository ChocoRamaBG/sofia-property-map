# Sofia Property Map

An InfinityFree-compatible React + PHP + MySQL website for looking up cadastral identifiers in Sofia and viewing register rows linked to each identifier. The private GitHub repository uses this directory as its root.

## What the current data means

- With the official v2 parcel catalogue active, current map markers are strictly verified interior points derived from the latest completed 24 Sofia (68134) land-parcel exports. New IDs do not need a MySQL row or another workbook import. A point is an orientation marker, not a boundary. The translated coordinate workbook remains the legacy fallback and historical coordinate source; its original publisher URL and capture date are unknown.
- **Points / Boundaries** is a separate map choice. Boundaries come from full published Polygon/MultiPolygon geometry in the 24 official KAIS cadastral SHP exports, transformed from BGS2005 / CCS2005 (EPSG:7801) to WGS84 for display. This adds actual published outlines; the coordinate workbook remains a point source. The source's native AREA and PERIM appear in polygon tooltips. No shapes are guessed from markers or area values, and no vertices/rings/holes are simplified or repaired. The declared coordinate transformation operation accuracy is 1 metre; the display is not a certified cadastral sketch or a field survey.
- Register records are snapshots from supplied workbooks or completed register captures. Each plot page shows the official register and capture date; workbook filenames are retained only in the private import audit.
- A register row is linked only when the extracted row text contains an exact cadastral identifier. The importer does not match addresses or nearby points.
- A missing linked record does not establish that a document is absent from the original register. Use the linked municipal register for verification.
- The initial core workbooks are from May 2025. The legacy certificate workbook has an unknown capture date and contributes only rows containing exact parcel IDs. Certificate issue dates are preserved separately from capture dates.
- A linked certificate for putting a building into use is evidence recorded for the parcel. A missing record does not prove that a building has no permission, and a parcel can contain multiple buildings. The UI uses this distinction for the Act 16 filter.
- Clicking a plot shows the stated addresses, districts, construction descriptions and scopes from all linked sources, followed by every original field and retained observation. Register navigation includes permits, design visas, certificates and archived certificates. Act 16 is a supplemental summary. The coordinate source contains no cadastral area, ownership or land-use attributes.
- A separate exact-ID cadastral snapshot comes from the published land-parcel ZIP exports in [KAIS Open Data](https://kais.cadastre.bg/bg/OpenData), covering the 24 Sofia districts under EKATTE 68134. Its `AREA` field describes geometry in BGS2005 Lambert Conformal Conic with metre units, so the area is expressed in m². It is shown as geometry area rather than the legally certified area of a cadastral sketch. Stated address, district, territorial purpose, permanent use, property category and approval order are retained separately from construction-register evidence. No owner names are imported.

## Cities

The map serves Sofia (default), Burgas (`/?city=burgas`) and Pleven (`/?city=pleven`). Changing the city opens a clean page. **Refresh Burgas and Pleven parcels and construction registers** captures each official parcel export, reads the municipal registers, builds the three snapshots, exercises the real PHP API on them and, on `main` only, publishes under `private/cities/<key>/`. The registers are checked every week and the parcels once a month. Pull requests run the same capture without credentials or publication.

Pleven's yearly Excel files are read from pleven.bg on every run. The open-data portal refuses GitHub's servers, so the Burgas registers are captured on an ordinary computer: run `python scripts/burgas_registers.py capture` and commit `scripts/data/burgas-registers.json.gz`. Natural persons' names are removed before the file is written. Then run the city workflow, or wait for its weekly run.

To release a change that affects both code and city data: run **Publish SofiaPermits website** first, then the city workflow. Until both have run, a new city reports that its data has not been published; Sofia is unaffected. Run the city tests separately with `python scripts/test_burgas_city.py` and `python scripts/test_pleven_city.py`, because one process works on one city.

## My plots

A visitor can collect up to 100 plots per city. The list and its names stay in `localStorage`; `api.php?action=plots&ids=` (at most 20 identifiers) returns their verified shapes at any zoom, independent of filters. The highlighted layer uses screen-pixel line widths so small plots stay visible, and the rest of the map can be hidden.

## Project size

`scale=whole` keeps documents for complete buildings (new buildings, added floors, extensions, whole-building conversion or renovation); `scale=large` also leaves out single-family houses and villas. `scripts/project_scale.py` reads the stated description, because registers rarely state a size: the first thing named is the subject, so a cable to a building is not a building. Edit only that file, add real examples to `scripts/test_project_scale.py`, run `scripts/generate_project_scale_php.py`, then run **Publish SofiaPermits website** followed by **Rebuild register filters from published observations**.

## Facts stated by the registers

`scripts/document_facts.py` reads only what a document states: type of work, kind of building, floor area, floors, category, client type (never a person's name), entry into force and the legal basis of a visa. It is the only place to edit these rules. `scripts/generate_document_facts_php.py` writes the same rules to `public/document-facts.php` and the labels to `src/lib/documentFacts.json`; `scripts/test_document_facts.py` checks that all three agree. Append new options at the end of their group and rebuild every index afterwards, because the option order decides the stored bits.

`facts=work-new,work-extension,floors-3` accepts any option of one group and requires every group, in the same document. A document that does not state a fact is left out. The registry filter index (version 3) also holds `registers`: how many records each register has, their period and which fields they state, shown under **Строителни документи → Регистри**.

After changing these rules run **Publish SofiaPermits website**, then **Rebuild register filters from published observations**.

## Plans, applications, orders and restrictions (Sofia)

`scripts/planning_registers.py` reads the public planning registers of nag.sofia.bg once a week (**Refresh Sofia planning registers**, also run by the monthly refresh): development plans and applications for visas and plans, planning orders, change-of-use permits, council reports, construction control orders and planned expropriations. It also keeps the official page of every permit, certificate and visa, so the plot panel links to the document itself.

- Every register must return as many rows as it announces, otherwise nothing is prepared.
- A record belongs to a plot only through a full cadastral identifier that it states. The identifier of a building or unit begins with that of its plot.
- Names of people, fines and offence cases are not kept. Letters are linked only when the municipality marked them as redacted.
- The plot panel always lists the client and the construction supervision. Sofia names the supervisor only in Act 16; Burgas and Pleven publish none. Private clients are counted, not named.
- `scripts/deploy_planning_ftps.py` uploads new files under `/htdocs/private/planning-snapshots/<id>/`, checks each one and changes `planning-active.json` last. An unchanged snapshot is not uploaded again.
- `public/planning-data.php` answers `action=planning` (a register as a list), adds `planning` and `document_links` to `action=plot`, and filters the map with `planning`, `planning_since` and `planning_without`.
- After changing the option names run `python scripts/planning_registers.py --labels`.

`scripts/planning_cities.py` (**Refresh planning notices of Burgas and Pleven**) gives the same snapshot for the other cities, under their own private directory. Burgas publishes notices on burgas.bg: plan projects, planning orders, issued visas, expropriation, illegal and dangerous buildings. Pleven publishes spreadsheets on pleven.bg: decisions and orders for plans, building passports and movable objects. The text of a Burgas notice names its receivers, so only its kind, number, date and plots are kept, and a link that would spell a name goes to the list instead. Neighbouring plots named as borders are not linked.

"Has a permit, lacks Act 16" compares documents: Act 16 hides a plot only when it is not older than the permit and, for a building permit, is for a building too.

## Companies in the Commercial Register

`scripts/data/register-archive.csv.gz` fills in companies the extract does not have. It comes from the Registry Agency's open data (data.egov.bg, CC0; daily change files, 2021 to 09.01.2023), holds only company facts and the date of each entry, and is never preferred to the extract. The portal does not admit automated programs, so the owner downloads its ZIP by hand and `scripts/register_archive.py --source <zip>` rebuilds the file. Keep that ZIP out of the repository: it names people.

Each client and supervisor that is a company links to its official page. `scripts/company_register.py` (**Refresh company register index**, weekly) indexes the owner's extract of the Commercial Register (repository `bulgarian-company-register`) by name: UIC, legal form, seat town and date, without persons, addresses or sole traders. `public/company-register.php` states a UIC only for exactly one match; otherwise the link opens the official search by that name.

## Companies by address in Burgas and Pleven

`scripts/city_company_addresses.py` (**Refresh companies by address in Burgas and Pleven**, weekly) links a company to a plot only when its street and number, or its housing estate and block, belong to exactly one plot of the official cadastral export, and any stated quarters agree. No persons, contacts or apartment numbers are kept. `public/city-businesses.php` answers `business-data.php?city=…&action=plot`; the map layer of companies stays Sofia-only.

## Names of private clients

Permits name private persons as clients. `public/people-access.php` replaces them with their number in every public answer, and no search reads them, signed in or not. After a password the plot panel lists the names of that plot. An entry counts as an organization only when it is recognised as one; anything unclear is treated as a person.

The password is the repository secret `NAMES_PASSWORD` (12 characters or more, different from the hosting password). **Publish website** stores only its hash in `/htdocs/private/people-access.php`; run it again after changing the secret, which also ends open sessions. Without the secret nobody can see the names. Five wrong attempts from one address pause signing in for 15 minutes.

## Several documents on one plot

The plot panel opens one document at a time, with a button for each. On the map every document of the open plot is a pin joined to the plot by a line; a pin opens its document. With a filter only the documents that answer it are shown and pinned, and one button reveals the others. The Act 16 and visa status always covers the whole plot.

## Map and search filters

The filter panel is identical in every city: one row for each document type (any, has, lacks), with an issue period under a required type, then kind of project, land area and cadastral attributes. A register that a city does not publish stays visible as having no data. Rows combine with `match=all`; older links with `match=any`, `no_records`, a stated district or a shared date range still work. Plot details name only companies stated as client or construction supervisor (`companies` on each document), never natural persons.

`exclude_types` leaves out every plot with any linked document of the listed types, whatever its date (for example a permit but no put-into-use certificate). It combines with every other condition and cannot name a type that is also required. Absence of a linked certificate does not prove that a plot is empty: some certificates state no exact plot identifier or belong to another register.

Submitting a search phrase adds a removable map condition. Up to eight phrases (120 Unicode characters each) can be combined with **All phrases** (the default) or **Any phrase**. Company names, addresses and other original scalar register-field values are searched case-insensitively, together with cadastral identifiers and available official cadastral district/purpose/use/property-category labels and codes. Phrases stay intact; spaces and commas do not split company names. Every matching mapped plot enters the viewport and normal cluster aggregation; the list is a forty-result preview, not the map's limit. Search totals distinguish matches with and without coordinates. Adding or removing phrases or changing their mode fits the map to all mapped matches. Draft typing does not replace submitted conditions, and opening a result retains them. Search phrases combine with the other selected filters and survive the no-linked-record choice; that choice cannot match construction-register text. Search values are kept in the shareable page URL and are never sent to analytics.

Opening a property while search is active keeps the submitted phrases, mode, filters and result list. **Back to search results** and closing the details restore the map centre/zoom from before opening the first property, along with the result-list scroll/focus. On mobile they reopen the search sheet; Escape and backdrop dismissal follow the same return path. Switching properties preserves the original search map view. Changing filters starts a new search context.

Document types are independent selections. The default mode matches at least one selected type; **All selected** requires each selected type. District, a stated address and construction-description keywords can be combined with those selections. These conditions must match one original observation; in All selected mode, each document type must have a qualifying observation. The no-linked-records choice is exclusive and clears conditions that require a document.

Each document type has its own issue-date period: `permits_date_from/to`, `visas_date_from/to`, and `certificates_date_from/to`. Every active period is a required condition, even in **Any selected type** mode. Its matching observation must also meet the shared district/address/description conditions. Unknown document dates cannot satisfy a period. Certificates include the retained legacy source. Metadata exposes the available dates of unique observations linked by exact cadastral IDs, rather than claiming dates for the full original register. Old shared `date_from/to` links remain supported and show a visibly removable common period; editing a new scoped period clears that old period.

Parcel-area filters use `area_min_m2` and `area_max_m2`, inclusive bounds on the published cadastral geometry area. They combine with all document conditions and can also be used with **No linked record**. Only exact-ID matches with a known, unambiguous area can satisfy an active area range; other map points remain visible when no area condition is set. Conflicting records for one identifier are retained as separate variants and excluded from area conditions; no version is selected and their areas are not summed. Construction footprint, gross floor area, sports surfaces, and regulated plot descriptions are never substituted for land-parcel area. The private immutable cadastral snapshot has its own validated manifest, streamable TSV index and bounded details shards, selected by `private/cadastre-active.json`.

The primary cadastral section filters official district, territorial purpose, permanent use and property type. Each dimension supports multiple selected values with OR matching; dimensions combine with AND, together with area and all active document conditions. `cadastre_districts`, `cadastre_purposes`, `cadastre_uses` and `cadastre_property_types` accept comma-separated stable keys. These conditions also work with **No linked record** and survive that selection. Missing exact cadastral matches, conflicting IDs and missing values in a selected dimension cannot satisfy the relevant condition. Unknown values in unselected dimensions do not exclude a parcel. Counts in cadastral option lists describe usable parcels in the full official snapshot; mapped results also require an existing coordinate point. Lists are searchable and retain the official labels and codes.

Districts and addresses in document filters come from explicit register fields. Housing, business, infrastructure, public facility and parking categories search literal words in the original construction/object description; they are not official cadastral land-use classifications. Counts beside document types describe the entire mapped dataset. Opening a property always returns all linked records, regardless of filters. Active filters are preserved in the page URL for sharing.

The map groups points into world-anchored Web Mercator cells of 128 screen pixels. Each additional zoom level divides a parent cell into four smaller cells. Bubble size reflects its full point count. Clicking a bubble fits its matching points' bounds with a maximum advance of two zoom levels. At zoom 17 or higher, views with up to 1,800 matching points show individual points; denser views retain complete aggregates. If an unusually large requested view exceeds 1,800 groups, the API uses a coarser level to keep every matching point in the response. Moving or zooming retains the previous groups while the new view loads; changing filters clears the previous results.

## Official transaction statistics

Open `/?view=activity&tab=market&section=transactions` to show and focus the official sales section directly. An explicit supported tab overrides the saved inner tab on initial load; the market-context header also provides a visible sales-and-mortgages shortcut. These query parameters retain the existing map workspace hash behavior.

The construction dashboard's market-context tab reads `public/data/transactions-context.json`, a separate bounded schema-1 snapshot of quarterly Registry Agency reports. `scripts/refresh_transaction_context.py` captures the official catalogue and PDF tables from 2015 onward, validates the office/column/national totals, selects the exact Sofia office row, and retains source URLs, hashes, known publication dates, retrieval dates and revisions. Counts are registered sales across all real-estate types in the registration-office jurisdiction, not unique apartments, neighborhood totals or sale prices. Contractual/legal mortgage counts are separate registrations and must not be read as the proportion of purchases financed by credit. The chart preserves missing quarters, annual change needs the exact year-earlier quarter, and a trailing-12-month sum requires four consecutive quarters.

Install `scripts/requirements-transactions.txt` to prepare the PDFs locally. Run `python scripts/refresh_transaction_context.py --output public/data/transactions-context.json`; an existing output (or explicit `--previous`) is validated and merged before atomic replacement. The monthly workflow has an independent `official-transactions` job, and **Refresh official Sofia transaction statistics** refreshes just this dataset manually. Both share one publication concurrency group. `deploy_site_ftps.py --fetch-transactions --input public` fetches the validated hosted history; `--transactions-only` publishes the complete result over verified FTPS, with atomic rename and byte/hash readback. Failed captures keep the hosted file. The completed dated snapshot is retained as a private Actions artifact for 90 days. Normal frontend publication bootstraps an absent file and preserves any existing validated hosted transaction snapshot, including newer data. The JSON is at most 256 KiB and includes no person, owner or parcel-level record.

The new activity series complements NSI price indices and asking-price history; it does not create a tested price forecast. Geography, seasonality, reporting dates and unknown observations remain explicit. A future forecasting model needs time-ordered evaluation on later unseen periods, comparison with simple baselines and reported uncertainty rather than an assumed fixed lag from transaction counts to prices.

The manual **Verify the published SofiaPermits website** workflow reads public hosting files over certificate-verified FTPS without changing the server. It follows the actual deployed entry HTML and hashed modules, confirms that the transaction statistics and tooltip wrapping styles exist, and validates the hosted transaction JSON. Its artifact contains file hashes and aggregate dataset coverage. This verifies deployed-file evidence; it does not claim that a browser rendering session was performed.

## Data storage

### Official parcel boundary layer

`scripts/build_boundary_snapshot.py` reads verified cached official ZIPs and produces a flat prepared directory containing `manifest.json`, a bounded spatial TSV index, an explicit unusable-ID index, and full GeoJSON feature shards. Exact duplicate observations deduplicate; conflicting or invalid IDs are quarantined and reported. The initial verified build accounts for 159,021 source observations, yielding 159,008 usable polygons and 12 unusable IDs, with 2,840,374 vertices in 114 shards. These are snapshot figures, not a guarantee of current official completeness.

`GET api.php?action=boundaries` applies the existing property filter contract to mapped exact IDs selected by geometry bbox intersection, plus in-view point fallbacks where usable geometry is absent. It never joins adverts or address geocoder locations to parcels. It requires zoom 16 or closer and returns complete geometry and fallbacks only within 600 combined items, 100,000 vertices and 3 MiB; broader, denser or unavailable captures return explicit fallback status. The UI retains complete points/clusters for those cases. Polygon clicks open the same full property evidence. The source/capture date and the geometric-area/perimeter qualification remain available in the compact map information popover and tooltips.

The read-only PHP geometry module is `public/boundary-data.php`, deployed before `api.php`. `scripts/deploy_boundary_ftps.py fetch|validate|publish` validates all source counts, file hashes, local paths and continuity, uploads over certificate-verified encrypted FTPS, verifies every file, then atomically selects the immutable `private/boundary-snapshots/<uuid>/` tree using `private/boundaries-active.json`. A verified previous pointer remains available. No public write URL, database migration or external geocoder is used. Index files stay under 10,000,000 bytes; individual GeoJSON shards stay under 1 MiB. The initial full snapshot is about 122 MiB.

The independent official-cadastre job of the monthly workflow invokes **Refresh official Sofia parcel catalogue and boundaries**. The same workflow can be started manually. It publishes cadastral attributes first, then activates the current ID catalogue and geometry together, retaining a source/hash/change manifest artifact for 31 days. Install `scripts/requirements-boundaries.txt` for local geometry preparation. Ordinary website publication does not alter the active boundary dataset.

MySQL stores the coordinate points and original imported records. The API prefers htdocs/private/registry-active.json, a small manifest pointing to a complete immutable snapshot under htdocs/private/registry-snapshots/<snapshot_id>/. If the active manifest is absent, the API continues to support the original htdocs/private/registry-data.json format. An invalid active manifest stops the request; it is not silently replaced with older evidence. The private directory's .htaccess prevents public downloads. GitHub publishes prepared files; it does not connect to InfinityFree MySQL or invoke a hosted import/cron URL.

The snapshot retains all 335 unique records from the three initial workbooks, plus 2,652 legacy certificate rows with exact parcel IDs. Legacy rows without exact identifiers remain in the supplied workbook. Bootstrap output is about 3 MB and remains supported as a single file. Monthly publication uses version 2 so accumulated observations do not need to fit in one hosted file.

Version-2 snapshots have a manifest of at most 256 KiB, a parcel lookup index of at most 9.5 MB (the host refuses files over 10 MB), and JSONL document shards of at most 1 MiB each. Their maximum document count is 100,000. Local reconstruction and total published files have a 128 MiB limit; the larger reconstructed local file is never uploaded to the host. Reaching any index, shard, manifest, document-count or processing limit stops publication and preserves the currently hosted snapshot. Capacity depends on record size and the number of exact parcel links, as well as document count. The PHP reader releases decoded index entries as it builds compact internal lookups to reduce memory use.

To add supplied historical workbooks to an existing hosted snapshot, fetch it first and keep the fetch metadata sidecar. Run the local archive importer from the website directory:

    python scripts/bootstrap_registry_sources.py --previous seed/deploy/previous.json --output seed/deploy/archive-merged.json --audit seed/deploy/archive-audit.json

The importer recognizes the historical column layouts, skips exact duplicate workbook copies and spreadsheet QA counters, adds only records with exact parcel identifiers, and preserves all existing observations. Changed record values remain separate observations. Archive capture dates remain unknown when the filename does not record a full year. Build the merged result as a fresh sharded snapshot and publish using the original fetched previous.json and its sidecar:

    python scripts/build_registry_snapshot.py --reshard --previous seed/deploy/archive-merged.json --format sharded --output seed/deploy/archive-publish
    python scripts/deploy_registry_ftps.py publish --input seed/deploy/archive-publish --previous seed/deploy/previous.json

Subsequent monthly merges retain these archive observations.

## Automatically refreshed parcel identifiers

The monthly workflow has an independent `official-cadastre` job calling `refresh-boundaries.yml`; it runs even if a construction-register parser fails. The same workflow can be started manually as **Refresh official Sofia parcel catalogue and boundaries**. It captures all 24 official KAIS Sofia land-parcel archives, checks continuity and coverage, prepares attributes and unchanged full polygon geometry, then publishes via verified FTPS. Attribute activation is separate; catalogue membership, point locations and full boundaries share one boundary snapshot and activate together. There is no public write endpoint or remote MySQL import.

Boundary snapshot v2 adds a bounded `catalogue.tsv`: sorted unique ID, nullable latitude/longitude, source ordinal and `mapped|unavailable` point status. It includes every unique source ID, including invalid/conflicting geometry. Points must lie strictly inside both native and rounded published polygons, respecting holes/disconnected parts; otherwise the ID remains searchable with no invented coordinate. API current map/search/meta and construction-document map links use this catalogue rather than the old coordinate table; existing document, area, attribute and phrase filters apply to all current IDs. Legacy boundary v1 remains supported until a complete v2 is activated; an invalid active v2 fails closed.

A parcel split can therefore remove the parent ID from the current map and add child IDs automatically on the next complete official capture. Exact lookup retains parents with saved document or legacy coordinate evidence, with **not present in the latest snapshot** status. Earlier immutable catalogues remain available for audit; this is not a complete public register of every historical identifier or successor relationship. No parent document, ownership or successor relationship is copied to a child by proximity or inference. Missing source membership alone is not proof of legal cancellation. This catalogue covers land parcels under Sofia's 68134 settlement code, not building/apartment suffix IDs or other municipality settlements. Source publication and capture dates remain explicit; refreshes are scheduled snapshots, not a real-time government API.

The publisher fetches and verifies the previous complete ID set (including v1 exclusions) before reporting new/absent/unchanged membership. A hash-checked local sidecar binds that comparison to the fetched previous pointer; partial or unverified data cannot imply deletion. Earlier immutable snapshots and document observations remain retained. `changes.json` reports source membership changes separately from parcels that merely became newly mappable on this website.

## Daily offers dashboard

The **Offers & prices** workspace reads a separate private imot.bg market snapshot through `market.php`. The original Master Summary supplies an explicitly dated September 2024 historical baseline; it never creates daily alerts. Daily collection covers public two-, three- and four-room apartment sale listings across the source's Sofia catalogue locations, including nearby settlements, without the old construction-year restriction. Other categories and rentals are outside this scope. An advert ID is not a unique property ID.

The consolidated collector replaces 73 desktop neighborhood scripts and 18 No Data scripts. It reads public list cards with a single worker paced at least two seconds apart, uses `lxml` to recover the source's malformed HTML, and divides capped searches using the source's native price bands. Exact stable totals must reconcile in every search leaf before publishing. Unknown prices remain visible but do not enter financial comparisons. Source challenges, a changed catalogue, incomplete counts or capacity limits stop publication and leave the active snapshot in place.

Price comparisons use **asking EUR/m²**. Method 3 groups by neighborhood, apartment type, VAT basis, advertised construction-age cohort (from 2021, before 2021, unknown), completion stage, area basis and floor band; peers have area within ±25%, and match condition when the candidate's condition is known. At least eight eligible peers on the same reference street take precedence over the neighborhood sample. Method 3 also separates advertised construction, furnishing and elevator evidence; known actual construction years match within ±10 and numeric floors within ±2, while planned years are never interpreted as age. The candidate is excluded. A potential bargain requires at least 20% below that median with at least eight other adverts. Differences >=60%, text-derived exceptional sale terms, and contradictory completion claims require review and cannot alert. Unknown VAT stays separate; default alerts require known VAT, with an explicit local opt-in for the unknown group. Area, price-basis or comparison-attribute edits suppress alerts. A new comparison method establishes a baseline while retaining prior first-seen dates and price history. Unknown currencies are never assumed. Neighborhood figures remain broad asking-price statistics, not transaction prices.

Individual **asking-price estimates** multiply peer median EUR/m² by advertised area. The displayed low/high range uses peer 25th/75th percentiles; it is not a confidence interval, sale-price prediction or professional market valuation. Sparse peer samples display an explicit unavailable state. Each estimate reports matched/missing factors, sample size, spread, and asking-price position below P25, within P25–P75, or above P75. Attribute completeness does not imply statistical confidence or independently verified facts.

Area-basis claims require an explicitly labeled numeric m² value matching the card area within both 0.5 m² and 1%. Matching conflicting bases remain unknown. A description mentioning a different net area cannot relabel the card's gross area, and a terrace amenity cannot imply that terrace area is included. Analysis/cache versions distinguish this evidence rule from older captures; old unmatched claims are downgraded to unknown until reanalyzed.

The listings map uses `public/data/market-georeference.json`, an offline reference of grouped KAIS street/quarter points. `scripts/build_market_georeference.py` reads the verified 24 cadastral exports and existing coordinate workbook, associates exact official IDs internally, then discards IDs and house numbers from the generated output. Median centers are rounded; circles describe reference areas. Sparse, ambiguous and unsupported places remain unresolved. No advert is joined to an official parcel. Office addresses and nearby-road mentions cannot become property locations. The reference has its own capture date and remains unchanged until deliberately regenerated from updated verified source files; a daily ad capture does not refresh cadastral coordinates. The generated safe reference is committed in this same repository and published with the site.

The source card's professional profile supports the `agency` seller label. `private` requires an explicit ownership/seller claim, not merely an absent profile or commission-free wording; contradictory signals remain `unknown`. Cards derive minimal completion/condition/area-basis/risk claims. `imot_enrichment.py` reads up to 1,200 full descriptions in a 45-minute budget per daily run, prioritizing new/changed/potential listings, then old evidence. Unchanged-card evidence can be reused for at most 30 days. The dashboard discloses partial coverage and per-ad dates. Descriptions, agency office locations, private-seller contacts, broker personal names and photographs are never retained or published. The user-authorized professional agency identity and public phone/site are extracted only from an evidenced professional seller block (legacy or current DOM), with provenance, strict URLs and a closed public schema. Structured property fields and transient descriptions supply furnishing, construction, actual/planned year, floor and elevator claims; missing or conflicting facts stay unknown. No bulk geocoder or external language service is used.

The dashboard provides neighborhood mean/median and sample sizes, top comparisons, combined listing filters, a bounded market history and local alert preferences. Only factual fields and original advert links are public; descriptions, photos and private-seller contacts are excluded. Advertised Act 16 or construction status is an advertiser claim and is never joined to official records by address or proximity.

### Bounded market overview and publication health

The market summary retains complete neighborhood/VAT statistics and exact fine-grained cohort counts. Detailed comparisons live in the complete paginated listing shards; unused cohort arrays are not repeated inside the overview. The original 2 MiB summary limit remains enforced. The first 30 top offers and 50 daily candidates are explicit previews with reconciled counts; alert queries paginate the complete `daily_only=1` feed.

After publication, `verify_market_snapshot.py --expected-pointer ... --require-fresh` reads the active pointer, manifest and hash-checked summary over verified FTPS, reconciles the published counts and requires the original daily capture to be within 48 hours. The daily workflow retains this readback report. General website verification reports market capture age separately; `require_fresh_market=true` makes stale prices a verification failure. A green asset check alone must never be presented as a successful price refresh.

Manual recovery can set **reuse_enriched_run_id** to an original completed daily run whose full capture and enrichment succeeded within six hours, even when a later build failed. This is mutually exclusive with raw capture recovery. The recovery checks same-repository main-branch origin, successful source-step timestamps, artifact hash/ZIP bounds, unchanged source prices/identities/context, and the current closed enrichment schemas. It preserves exact raw/enriched bytes and original capture/check dates, then runs the current comparison builder and verified publisher without another crawl. Scheduled runs leave both inputs blank and perform the normal fresh crawl. Certificate verification remains mandatory; provider TLS expiry stops the update.

### Buyer purchase budget

Every listing shows an estimated cash purchase budget alongside the asking price. `src/lib/purchaseCosts.js` contains dated official source links, the progressive notary tariff/cap and euro conversion, Sofia acquisition tax (3%), registration (0.1%, minimum €5.11), and separate property/notary/commission VAT handling. The user assumption is agency commission 3% including VAT, private seller 0%; unknown sellers explicitly budget for agency commission. All assumptions are editable. Unknown property VAT shows two scenarios rather than one purported final total.

The tax/notary/registration base uses the higher of full consideration and a property-specific tax valuation. Municipality and buyer fee share are explicit assumptions, with optional deed drafting and additional financing/legal/document costs. Missing extra costs remain stated exclusions. Shared local preferences store only allowlisted rates/settings; negotiated prices, tax valuations, VAT overrides and extra amounts are isolated per displayed listing and not persisted. This is a transparent purchase budget under stated assumptions, not a final notary invoice or an amount of mortgage cash equity. Financial arithmetic, malformed input, tariff thresholds, privacy and legacy/new PHP schemas have dedicated tests.

### Daily/manual GitHub update

All cloud code lives in the existing private `ChocoRamaBG/sofia-property-map` repository. `.github/workflows/daily-imot-refresh.yml` is started every day by **Site updates**. To run one complete refresh manually, open **Actions → Refresh Sofia asking prices → Run workflow** on `main`. The workflow fetches the verified previous state, captures every configured search, builds comparisons and changes, validates all hashes and counts, then uploads over verified FTPS using the existing `FTP_HOST`, `FTP_USER` and `FTP_PASSWORD` Actions secrets. A green completed publication automatically changes the website's dataset; no SQL import or second button is required. GitHub can delay scheduled jobs.

The first complete daily capture establishes an alert baseline. Later new adverts, reduced prices and newly eligible comparisons can generate website alerts. Users save their neighborhood/type/discount preferences inside the dashboard. Preferences and seen event keys remain in that browser. While the website's browser tab is visible, the summary refreshes every minute, including the map's alert badge. There are no emails or background browser push notifications. Historical captures and captures older than 48 hours cannot alert.

Advanced recovery: the optional **reuse_capture_run_id** field reprocesses a verified complete source capture from a finished daily workflow within the last six hours, preserving its original capture timestamps. Leave it blank for every ordinary fresh refresh. Recovery accepts only this private repository's daily workflow and exact allowlisted capture JSON from a bounded, verified artifact archive. Incomplete checkpoints remain private audit evidence and can be resumed by the local collector within six hours with matching configuration/catalogue/policy; they are never published as a completed market snapshot.

### Market storage and retention

`private/market-active.json` points to a verified immutable `private/market-snapshots/<uuid>/` tree, with a summary (<=2 MiB), manifest (<=256 KiB), <=256 public listing shards (<=250 rows and 256 KiB each) and a compressed private state (<=9 MiB uploaded, <=64 MiB expanded). Compression keeps each hosted file below InfinityFree's upload limit; both compressed and expanded sizes/hashes are verified. The original uncompressed historical state remains supported. The bound is 50,000 unique listings and a 96 MiB capture. Manifest completion counts and a hash are crosschecked with full search evidence in the private state. Public APIs never expose the state or private audit.

Activation uses verified upload/readback and atomic rename, retaining a verified previous pointer. After successful activation, market-only retention keeps the latest seven completed snapshots plus current/previous referenced snapshots. Only fully verified older unreferenced allowlisted market UUID trees can be removed; unexpected layouts stop cleanup and incomplete unverifiable directories remain. Registry and cadastral snapshots are preserved independently. Complete private captures/prepared snapshots are also retained as Actions artifacts for 31 days. Private price history is bounded to 90 days and 64 changes per listing; aggregate history keeps 180 completed captures. Missing adverts are not described as sold.

Install dependencies and run a local capture/prepare flow from this website directory:

    python -m pip install -r scripts/requirements-imot.txt
    python scripts/deploy_imot_ftps.py fetch --output seed/daily/previous-pointer.json --state-output seed/daily/previous-state.json
    python scripts/imot_scraper.py --output seed/daily/capture.json
    python scripts/imot_enrichment.py --input seed/daily/capture.json --previous-state seed/daily/previous-state.json --output seed/daily/capture-enriched.json --limit 400
    python scripts/imot_market.py --input seed/daily/capture-enriched.json --previous-state seed/daily/previous-state.json --output seed/daily/publish
    python scripts/deploy_imot_ftps.py publish --input seed/daily/publish --previous seed/daily/previous-pointer.json

The fetch/publish operations require FTPS credentials in the process environment. Never commit credentials or generated private output. Use fresh local fetch paths and do not publish concurrently with a cloud run.

## Street address navigation

The primary **Search** field recognizes street addresses and routes manual Enter/button submissions to map lookup. Cadastral IDs, document queries and company names keep their record-search behavior. Ambiguous names have an explicit **Search as a map address** action; recognized addresses also have a record-search override. Address queries are not added as parcel-filter phrases. Routing removes only an identical address phrase previously saved by the old record-only field. Address limits (3–160 characters) are independent of record-search limits. A single distinct location is centered automatically; multiple locations require selection. Queued requests are consumed once, including on mobile, and obsolete lookups cannot override a newer map navigation.

Manual address submission calls the same-origin `geocode.php` proxy, which uses OpenStreetMap Nominatim. No autocomplete or bulk parser geocoding is used. The proxy identifies the site, verifies TLS, restricts results to the Sofia area, globally paces requests to at least 1.1 seconds apart, applies conservative request limits, and keeps a private hashed-query response cache for at most seven days (150 entries/2 MiB). Trusted `private/geocode-config.php` can switch to an approved compatible HTTPS provider without a frontend release. The cache is incidental provider-policy state, not a dataset write endpoint.

Address selection moves the map and adds a distinct orange location marker above plot clusters. Results indicate address/street/area precision and attribution. Leading Bulgarian street-type prefixes are normalized for the provider. If a simple house number has no match, **Find street only** offers a separate manual lookup with the number removed; it never runs automatically. Address results never create parcel/document matches. Existing submitted property phrases, filters and search results remain available when switching search modes or visiting the offers dashboard. Active conditions stay visible in address mode with an explicit Show all properties choice. Address values and listing filters are never sent to analytics.

## Local development

Requirements: Node.js, Python 3.12, Chrome, PHP, and MySQL. Install the parser dependencies from the website directory:

    python -m pip install -r scripts/requirements-monthly.txt

    npm install

Start the local PHP API in one terminal:

    php -S 127.0.0.1:8000 -t public

Start Vite in a second terminal:

    npm run dev

Vite proxies API requests to PHP. Configure public/private/config.php from public/private/config.example.php and use a local MySQL database.

## Initial database import

1. Create a MySQL database and user in the hosting control panel. Copy public/private/config.example.php to public/private/config.php and fill it on the server. Never commit the real config file.
2. In phpMyAdmin, select the database and import public/schema.sql once.
3. From the project root, build the compressed seed files:

       python "Website Template/scripts/build_seed.py"

   The script reads the translated coordinate workbook and the three current source workbooks. It excludes coordinates outside the broad Sofia area (and invalid 1,1 sentinel rows), preserves source workbook names, and creates 5,000-row gzip SQL chunks under Website Template/seed/generated/.
4. Import the generated .sql.gz files in filename order: 00_sources..., every 01_parcels... chunk, then 02_documents.... If phpMyAdmin rejects a chunk because of its upload or execution limit, the script's FILE_ROWS setting can be lowered and the seed rebuilt.
5. Build and deploy the static app plus PHP API described below.

For later exports, pass the new workbook paths to the same builder:

    python "Website Template/scripts/build_seed.py" --coordinates "Coordinates/Translated_Coordinates/Translated_Sofia_Coords_Excel.xlsx" --permits "Razresheniya za Stroezh/exports/Building_Permits_ListAllDataFinalDD.MM.YYYY.xlsx" --certificates "Udostoverenie za Vuvezhdane v Eksploataciya/exports/Exploatation_ApprovalsAllDataFinalDD.MM.YYYY.xlsx" --visas "Vizi za Proektirane/exports/Projecting_Visas_DD.MM.YYYY.xlsx"

For a manual MySQL import from later Excel snapshots, use the documents-only option so you do not reimport the 155,000 coordinate rows. Use --permits, --certificates, or --visas to select the new workbook files:

    python "Website Template/scripts/build_seed.py" --documents-only --output "Website Template/seed/monthly"

Import the monthly files in filename order. The SQL uses upserts and does not delete older register observations; inspect source changes and database counts before each import.

## One place for all updates, "What's new" and failure alerts

**Site updates** (`.github/workflows/monthly-registry-refresh.yml`) is the only schedule of the site: companies and asking prices every day at 01:17 UTC, construction registers, planning notices and builder names every Monday at 03:17, and on the 1st at 04:17 also parcels, boundaries and statistics. To run it by hand choose **Actions → Site updates → Run workflow**. Every run ends with a table of its parts, deletes superseded data copies (the active and the newest three of each kind stay) and checks the hosting space and that the public company parser `ChocoRamaBG/bulgarian-company-register` is still adding data. Each publisher compares the prepared data with the hosted copy and publishes only a real difference. It then records the check, and what was added, in `private/news-<kind>.json` (`scripts/site_news.py`); `public/news.php` serves these to the "What's new" list. The files hold counts, plot identifiers, document types and dates, never names. `report-failure.yml` opens one GitHub issue when a scheduled update fails and closes it after the next good one. `scripts/check_hosting_storage.py` fails the run when published copies exceed 4 GB.

GitHub pauses schedules of a public repository after 60 days without any commit; it emails the owner, who can turn them on again under Actions.

## Burgas client names behind the password

The public copy of the Burgas registers withholds private clients. The owner can keep their names on the hosting: run `scripts/burgas_private_names.py --input <file saved from data.egov.bg>` on an ordinary computer and upload the result as `htdocs/private/cities/burgas/people-names.json.gz`. The site shows them for one plot after the names password. The file never goes to GitHub and nothing searches it.

## Monthly refresh through GitHub

InfinityFree permits [GitHub Actions FTP deployments](https://forum.infinityfree.com/t/using-github-actions-for-automatic-upload-to-infinityfree/111008). The workflow .github/workflows/monthly-registry-refresh.yml performs the work on GitHub's runner and uploads a completed dataset over verified FTPS. Its complete run is on the first day of each month at 04:17 UTC (06:17 in Sofia in winter, 07:17 in summer). GitHub schedules can be delayed; dates shown on the website describe the actual completed capture, not the planned run.

Configure these repository Actions secrets:

| Secret | Value |
| --- | --- |
| FTP_HOST | ftpupload.net |
| FTP_USER | Hosting account FTP username |
| FTP_PASSWORD | Hosting account FTP password |

Seed htdocs/private/registry-data.json once before enabling the workflow. From the local workspace's website directory, the bootstrap builder reads the original sibling workbooks:

    python scripts/build_registry_snapshot.py --bootstrap --output seed/deploy/registry-data.json

Upload that file into the protected private directory. The monthly workflow then:

1. Fetches the previous private register snapshot and cadastral pointer over FTPS.
2. Selects a date window with at least 90 days of overlap, extending back to the oldest core-source capture minus 30 days when a run was missed or the initial workbooks are old.
3. Runs the supplied Selenium parser approach for permits, certificates, and design visas in headless Chrome. It reads visible official headings and cells, selects the largest existing numeric page-size option when available, checks the filter and pagination, and requires the captured count to equal a stable register total. Repeated individual rows stop the capture for inspection.
4. Merges every completed capture with earlier observations. It retains legacy evidence and changed versions of a record.
5. Downloads all 24 official land-parcel exports listed in `scripts/cadastre-sofia-sources.json`, checks their district, projected metre units, row totals and identifiers, and retains the published AREA field and basic cadastral attributes. Conflicting IDs are quarantined with all safe variants. A drop of more than 20% in overall or substantial district coverage stops publication for review.
6. Builds separate immutable register and cadastral snapshot directories with bounded index and detail files. Both captures must validate before either is published. Publishers verify every uploaded file's byte count and SHA-256 by downloading it again.
7. Checks that each hosted pointer still matches the one fetched at the beginning, backs up its previous pointer privately, and activates each manifest by atomic rename. Register and cadastral activation are separate operations: a later publication failure can leave one valid dataset updated while the other retains its previous version. During the first version-2 register publication, the original single-file snapshot stays in place as a fallback. Older immutable snapshot directories are retained for recovery; this workflow does not delete them.

Partial captures, unexpected headings, repeated rows or pages, changing or missing totals, failed date filters, changed hosted data during a run, invalid parcel references or files exceeding their format limits stop publication. Existing snapshots continue to serve until a complete candidate is activated. Each fully completed register capture is retained as a private Actions artifact for 31 days even if a later source or merge fails. Completed merged and cadastral snapshots are also retained privately for 31 days. Job logs and each published dataset's completion date establish whether a run succeeded.

To run it immediately, open GitHub Actions, select **Monthly Sofia register refresh**, and choose **Run workflow**. Leave start_date blank for the gap-aware window, or enter an earlier DD.MM.YYYY date. For the initial May 2025 snapshots, the automatic window extends back to April 2025.

For a local refresh, provide the three FTP environment variables in the current shell and run from the website directory:

    python scripts/deploy_registry_ftps.py fetch --output seed/monthly/previous.json
    python scripts/deploy_cadastre_ftps.py fetch --output seed/monthly/previous-cadastre.json
    python scripts/build_registry_snapshot.py --previous seed/monthly/previous.json --choose-start-date
    python scripts/scrape_registers.py --source all --start-date DD.MM.YYYY --output seed/monthly/capture
    python scripts/build_registry_snapshot.py --previous seed/monthly/previous.json --capture seed/monthly/capture --format sharded --output seed/monthly/publish
    python scripts/refresh_cadastre.py --archives seed/monthly/cadastre-archives --output seed/monthly/cadastre-publish
    python scripts/deploy_cadastre_ftps.py validate --input seed/monthly/cadastre-publish --previous seed/monthly/previous-cadastre.json
    python scripts/deploy_cadastre_ftps.py publish --input seed/monthly/cadastre-publish --previous seed/monthly/previous-cadastre.json
    python scripts/deploy_registry_ftps.py publish --input seed/monthly/publish --previous seed/monthly/previous.json

Use the printed date in the capture command. Set NAG_HEADLESS=0 for a visible local Chrome window. The three original Python entry points in the sibling parser folders delegate to the shared parser and write completed JSON captures into their exports folders. The historical archive parser is not scheduled; its linked workbook observations are retained in every merge.

The cadastral snapshot covers published Sofia district exports under EKATTE 68134. It is refreshed in full on each run; coordinate points in MySQL remain a separate imported dataset. Download timestamps are recorded from the actual capture. If the official server omits Last-Modified, current publication time stays unknown; the catalogue's initially observed publication time is retained separately. Archive hashes and byte counts are preserved as provenance. Use a fresh output directory for each capture. The private format contains `cadastre-active.json`, a TSV index, bounded JSON details shards and, when necessary, `conflicts.json` under `cadastre-snapshots/<snapshot_id>/`. Deploy the matching PHP reader before activating this dataset.

The fetch command automatically prefers the active version-2 manifest. It validates and reconstructs its observations as a local version-1 JSON file for the existing merge logic. It also writes previous.json.fetch-meta.json beside previous.json. This sidecar records the original hosted manifest or fallback file's path, byte count and SHA-256, plus the reconstructed local file's SHA-256. Keep both files together until publication; comparing the reconstructed JSON to a hosted manifest would otherwise give the wrong result. An existing malformed version-2 pointer fails the fetch rather than falling back.

The sharded output directory contains registry-active.json and registry-snapshots/<32-character lowercase hexadecimal snapshot_id>/. Use a fresh output directory for each build; the builder refuses to replace an existing local active manifest. The manifest names index.json and documents-000.jsonl, documents-001.jsonl, and subsequent shards. Each shard line is a complete observation. New indexes set reference_format to tuple-v2-facets and map exact parcel IDs to [source-list position, document hash, manifest-shard position, facet-dictionary position]. A deduplicated dictionary stores each observation's stated district, issue date, address flag and description keyword mask. This supports viewport filters without reading every document shard. The reader and publisher also accept earlier tuple-v1 and object references; advanced conditions require the facet format. Only validated relative names are accepted. Deploy the updated PHP reader before publishing a compact index. FTP writes are restricted to these immutable private files, the active pointer and its temporary/previous copies. The private .htaccess is checked before either fetching or publishing. A failed upload can leave an inactive snapshot directory; rebuild to get a fresh snapshot ID instead of overwriting its contents.

For compatibility before version 2 is active, --format v1 still writes the original JSON format and publish --input path/to/registry-data.json still accepts it when it is at most 10 MiB. Once an active version-2 snapshot exists, publication requires a sharded directory. To recover the immediately previous version-2 snapshot, restore the verified private registry-active.previous.json as registry-active.json through the hosting file manager or FTPS. During the first migration, removing the new active pointer reactivates the untouched original registry-data.json. Retain the protected immutable directory referenced by any pointer you may restore.

## Build and upload to InfinityFree

New cadastral captures use `area-source-shard-facets-tsv-v2`: the four original TSV cells (ID, area, source position, detail-shard position) followed by purpose, use and property-type dictionary positions. `-1` represents an unknown attribute. District matches the validated source position. The manifest's bounded `facets` lists retain exact official code/label pairs with deterministic keys and usable-parcel counts. The reader and publisher continue to accept v1 area-only snapshots; attribute conditions require v2. To upgrade a previously captured snapshot without changing its source download evidence, use `python scripts/refresh_cadastre.py --upgrade-existing seed/deploy/cadastre-open-data/publish --output seed/deploy/cadastre-facets/publish` with fresh output paths. Existing download timestamps, raw archive hashes and source counts are retained; preparation time describes the new format generation.

    npm install
    npm run build

Upload the contents of Website Template/dist/ to the domain's htdocs directory using FTP or the hosting file manager. Keep api.php, .htaccess, private/, and the built JavaScript/CSS files together at the web root. Keep the database config at htdocs/private/config.php; the included private/.htaccess denies direct web access to that directory. The schema.sql file is denied over HTTP after upload.

The Vite output is static HTML/JS/CSS; PHP runs separately on the host for the read-only JSON API. InfinityFree free MySQL is accessible from hosted PHP/phpMyAdmin, not directly from a desktop app. See [InfinityFree's MySQL connection guidance](https://forum.infinityfree.com/t/connecting-to-mysql-from-an-external-application/49339).

The root `public/.htaccess` sends `Cache-Control: no-cache, no-store, must-revalidate` for the homepage, about and privacy HTML so a cached entry does not keep using an earlier asset hash after publication. Hashed assets retain normal caching and are kept on the host. Apply this root configuration separately when it changes; the static publisher preserves existing hosting configuration. A visitor who already cached older HTML may need a one-time reload ignoring cache (`Ctrl+Shift+R` in Edge), or open a fresh version query URL such as `/?v=20261013`.

## API

- GET api.php?action=meta
- GET api.php?action=viewport&north=...&south=...&east=...&west=...&zoom=...
- GET api.php?action=search&q=...
- GET api.php?action=search&search_terms=["phrase one","phrase two"]&search_match=all
- GET api.php?action=plot&id=...

No write endpoint or public administrator screen is included.

### Development activity dashboard

#### Task-oriented interface

The primary navigation has three workspaces: map, construction documents and offers/prices. Workspace modules load on first use and remain mounted to retain the user's research context. Map viewport requests pause outside the map; cadastral metadata and address lookup load only when those features are needed. Market watching that was explicitly enabled in this browser still starts its background summary/alert monitor without requiring a first offers visit. Once a workspace has been opened, switching away retains its filters and selected view. Lazy module failures show a localized refresh action rather than an unhandled blank page.

The construction workspace defaults to documents, with separate keyboard-accessible activity and market-context tabs. The offers workspace defaults to listings and separates neighborhood statistics and alert preferences. Advanced filters, long methodological text and full record fields use native disclosure controls. Applied conditions remain removable above the advanced groups. Plot source shortcuts open and focus the corresponding record disclosure; desktop details support Escape and search/map return paths remain intact. The site uses system fonts rather than a remote font request.

The map sidebar can be hidden without losing queries, filters, results or scroll position. Its dataset selector remains at the top while scrolling; mobile filters use the same controls in a dismissible sheet. Search and document types stay visible, while date, area and other advanced filter groups expose summaries and active counts. The map keeps zoom controls and one display/tools menu, which closes when leaving the map workspace. Details prioritize commissioning evidence, cadastral facts and a key document; additional records and companies expand in place without discarding fetched pages. Source dates, limitations and provenance remain accessible in disclosures. Dashboard cards prioritize asking prices and comparable-ad evidence, with optional estimates and extended official context below. Keyboard focus, Escape handling and layouts were checked at desktop, 375px and 320px widths.

Open `/?view=activity` or choose **Construction documents** in the main navigation. The explicit `view` query survives a first-visit hosting redirect that may discard URL fragments. Research filters, saved identities, chart drill-downs and the document list remain available when returning from an individual map point. Mobile navigation uses short labels, while full accessible labels remain available. Map document periods have independent two-handle issue-date sliders for permits, visas and commissioning certificates, with UTC day steps, keyboard/touch support and updates on release. Bounds come from each type's available linked-document dates; saved exact dates outside that extent remain visible and unchanged. Exact dates, year/month shortcuts and recent-period presets stay available in each row. Clearing a period restores no date restriction, including unknown dates; selecting any period requires its named document and excludes undated records. Multiple named periods require every named document, regardless of the any/all record-type toggle. Shared document icons and colors keep filters, results, details and the construction dashboard consistent. Deferred map navigation queues search bounds and selected points until the map is ready; a newer navigation or workspace history change invalidates obsolete address responses.

`public/data/housing-context.json` is a separate public statistical snapshot collected by `scripts/refresh_housing_context.py` from NSI HTTPS XLSX tables. It includes Sofia-city quarterly transaction-price indices (currently 2015 Q1–2026 Q2), and a distinct `construction` object for new residential buildings, dwellings and gross floor area in the whole Sofia-capital province (currently 2024 Q1–2026 Q2), split into permitted and started construction. The table geography, publication date, retrieval date, hashes, provisional status and unknown values remain explicit. The panel compares an exact year-earlier quarter when available and explains divergent building-count/housing-volume directions; it does not fit a price forecast from this short supply history.

The existing monthly/manual workflow has an independent `official-market-context` job. It first fetches the valid previously hosted context over verified FTPS, then refreshes all official tables and atomically publishes the completed JSON. This preserves older construction quarters when NSI's three-year workbook rolls forward. NSI failures retain the previous context and do not block the separate construction-register/cadastre job. Static website publishing also preserves newer hosted context and refuses to truncate its accumulated construction periods.

**Publish SofiaPermits website** is a manual GitHub Actions workflow in this same private repository. It builds the frontend, then uses `deploy_website_ftps.py` to back up and replace only the three allowlisted read-only PHP files (`development-data.php`, `boundary-data.php`, then `api.php`) over verified FTPS before publishing the static assets and switching entry HTML last. Host configuration, credentials and private datasets are not copied from the checkout. Existing monthly/daily data schedules remain separate.

`GET api.php?action=development` reads the same validated active register snapshot. It requires an available registry dataset; missing, corrupt or incomplete active data fails with the existing API errors rather than producing an empty successful dashboard. Upload `public/development-data.php` beside `api.php` when deploying the backend; the static site publisher intentionally does not publish PHP files.

Optional parameters are `type` (comma-separated canonical source codes, or `all`), `year`, `date_from`, `date_to`, stated document `district` facet key, `investor=any|known`, `q` (at most 120 characters), `period=month|year`, `offset` (0–2000), and `limit` (1–50). All provided conditions combine with AND; types combine with OR. The default feed contains 20 documents in descending issue-date order, with unknown dates last. Date constraints require an actual issue date, never the capture/import date. Narrow date/type filters to browse beyond the bounded pagination window.

The workspace supports multiple document types, an issue year or exact calendar month, independent from/to bounds, document district and stated-entity filters. Quick ranges use the current Europe/Sofia date for 30/90 days; **Latest available month** uses the newest known issue date among the selected document types, preserving the other conditions. Per-source `date_min`/`date_max` describe that available issue-date coverage. Pending draft changes are visible before submission. Chart windows can show 12/36/120 periods or all available history; calendar gaps stay missing and cannot be opened as zero-activity periods.

Users may bookmark up to 200 document identities in their browser. **Saved only** applies those identities across all matching pages, totals and chart periods, together with the other active conditions. The client sends this read-only lookup as a same-origin `POST api.php?action=development` with only `saved_ids` in an `application/x-www-form-urlencoded` body; ordinary filters stay in the URL. The backend validates at most 200 comma-separated 64-character hashes and performs no writes. This prevents the shortlist from exceeding common URL-length limits. An empty shortlist produces an explicit empty view. Bulk map navigation is offered only when every selected condition is supported by the map: no stated-entity restriction, no saved-only restriction, and current/archived certificates selected together. Every mapped exact identifier remains individually accessible, preserving the research view on return.

The response contains `filters`, global `facets` (`types`, `years`, `districts`), filtered `totals`, sparse `periods`, paginated `items`, exact-ID coordinate `bounds`, `pagination`, and `coverage`. Monthly/yearly counts describe available exact-ID-linked register documents. They do not represent complete official Sofia totals, starts, sales, ownership changes, legal-status changes, dwellings or floor area. Missing chart periods remain missing. `observed` means at least one linked document was observed; `partial` marks a calendar period open at a known source capture cutoff/current date; `completeness_known` stays false. Source capture cutoffs and issue-date coverage remain explicit, and historical imports are never labeled newly detected opportunities.

Revisions and repeated parcel links are counted once using source, stated document number, issue date and issuing authority (or stated district when the issuer is unavailable). Missing document identity uses a conservative raw-observation hash fallback and is reported separately. `coverage.observations`, `linked_observations`, `unlinked_observations`, `revision_observations`, `identity_fallback_documents`, unknown dates and per-source counts explain that distinction. Summary filters apply to the latest known-capture representative of a grouped document; known capture dates sort before unknown capture dates, with a stable hash tie-break where versions have the same or unknown capture date. Original observations remain available through plot details. All linked IDs across that document's retained observations count toward the filtered plot total, while each feed card lists the representative's exact stated IDs.

The feed exposes only bounded factual summaries and official register links, without spreadsheet filenames, contact details or cadastral owner names. `investors` contains only an explicitly stated legal entity/public organization, with its original field role (`Възложител` or `Инвеститор`). `investor=known` means such a safe published entity is present; it does not verify the investor, owner or finance contact. `first_observed_at` remains null because the historical snapshot does not establish a trustworthy change-detection baseline. A feed card exposes at most 100 IDs and marks truncation; original linked plot records are preserved. PHP streams the bounded validated shards twice, keeps compact identity summaries and a bounded page heap, and batches coordinate queries; it performs no writes or external calls.

`search_terms` is a URL-encoded JSON string array, accepted by both search and viewport actions; `search_match` is `all` or `any`. Legacy search `q` remains a single-phrase shorthand when `search_terms` is absent. The search response includes the forty-item preview, `total`, `mapped_total`, `unmapped_total`, `truncated` and the complete mapped-result `bounds`. Search and viewport apply the same phrase semantics; multiple phrases can match different observations of one parcel while document-specific conditions keep their existing same-observation requirements. Reading terms streams validated registry shards and uses the cadastral TSV/facet dictionaries without downloading all cadastral details. No new snapshot migration is required; monthly publication continues supplying the same complete evidence files.

## Company registered-office addresses

The separate company finder searches matched legal entities by company name or EIK and opens their associated parcel or official address-only details. Each linked plot has a **Companies registered at this address** section. This association does not establish who owns the parcel, where a company actually operates, or whether it is currently active. Company shareholders/managers are not imported as property owners.

Within Map, choose **Companies** to display all mapped locations, clustered with complete location/company totals. Name/EIK and evidence-level filtering constrain the entire map; Show all clears both. Construction filters retain their separate state. The direct link is `/?view=map&layer=companies`. Blue parcel pins use verified interior representative points respecting holes/disconnected parts; orange address-only pins retain the municipal point and no parcel identifier. Neither pin establishes an office entrance or ownership. Missing geometry/ambiguous locations stay unresolved. Legacy snapshots remain readable during staged upgrades.

`scripts/refresh_business_addresses.py` discovers every `registry_agency_data_mega[_partN].csv` in the supplied public export repository at one pinned commit. It verifies bytes/Git blob hashes, excludes unconfirmed identities and natural-person/sole-trader records, and deduplicates by confirmed EIK. The parser distinguishes house numbers from unit/contact tails, handles explicit numbers without `№`, and accepts an unspecified street type only when the full name/number resolves uniquely across every official type. Ranges, incomplete names and conflicting alternatives remain unresolved.

Version 2 adds the official Sofia Municipality address register and historical street-name CSV through `municipal_business_addresses.py`. Both fixed public resources are bounded, hashed and dated, with CC BY 4.0 attribution and GeoJSON default CRS84 recorded explicitly. Exact street/number or quarter/block/entrance candidates retain every source point and reference ID; ambiguous historical names are never replaced globally. `business_parcel_linker.py` requires every candidate point strictly inside the same valid non-transport parcel in native and published geometry. It rejects boundaries, roads/water/rail, conflicting IDs and mixed/outside points; no repair, buffering or nearest-parcel inference. A single exact official address point without such a parcel remains an address-only location. Raw role/person/contact text is never published.

Parcel companies carry `match_method` (`cadastre_address` or `municipal_parcel`) and municipal `reference_ids` where applicable. Separate address shards carry `municipal_address` records and no cadastral identifier. The manifest, indices and PHP API reconcile unique EIKs across both levels. The Companies map offers All / With parcel / Address only, source/method disclosure and separate percentages over the eligible Sofia extract. `located_companies` counts all mapped companies, `matched_companies` only parcel-linked companies, and `address_only_companies` the remainder. Documents continue linking only by their original exact cadastral identifiers. No paid geocoder or external bulk address calls are used.

Public business fields are restricted to company name, EIK, legal form, safely bounded activity, normalized registered street address, report date and official company-register link. Raw CSVs, arbitrary role text, owners' addresses, personal identifiers and contacts are never uploaded. A missing report date remains unknown. Source scope is the supplied export, not a claim of complete Bulgarian company coverage.

The **Refresh Sofia registered company addresses** workflow supports **Run workflow** and is also called independently by the monthly refresh. It captures fresh official cadastral exports, imports all current company parts, builds bounded private shards and publishes them over verified FTPS. Activation changes `private/business-active.json` only after the immutable snapshot verifies. Failed imports preserve the current snapshot. Updating files in the source repository alone does not change the website until this workflow succeeds.

Input growth is bounded at 64 parts of 128 MiB each, 8 GiB combined and 2 million processed rows. Hosted files remain below 10,000,000 bytes, with 1 MiB shards, 9.5 MB indices and a 128 MiB snapshot. Crossing a limit stops publication and preserves the prior active data.

For a verified local source cache:

    python scripts/refresh_business_addresses.py --company-dir seed/company-exports/COMMIT --cadastre-manifest seed/cadastre/publish/cadastre-active.json --cadastre-archives seed/cadastre/archives --municipal-cache seed/business/municipal --output seed/business/publish
    python scripts/deploy_business_ftps.py fetch --output seed/business/previous.json
    python scripts/deploy_business_ftps.py publish --input seed/business/publish --previous seed/business/previous.json

`business-data.php?action=meta`, `action=plot&id=...`, `action=address&id=address-...` (both paged), `action=search&q=...` (bounded 40-result preview), and `action=viewport&level=all|parcel|address` read the private snapshot. Name/EIK filtering always covers every matching map location. Company queries/results remain in page state when opening/closing details and are excluded from analytics. `--municipal-offline` reuses a fully verified reference capture; `--without-municipal` prepares legacy cadastral-only evidence for audit. Before the first v2 activation, run the website workflow with `api_only=true` to stage compatible read-only readers; the normal full publication verifies the active v2 indices and UI.

## Search indexing and optional Analytics

The homepage, about.html and privacy.html have public canonical URLs and are listed in sitemap.xml. robots.txt allows the app assets and public pages while excluding the API, private data and schema. The homepage includes Bulgarian metadata, social metadata, WebSite/WebApplication structured data and a useful noscript fallback. Filter URL variants use the homepage canonical. Individual plot selections do not create separate indexable pages.

The google-site-verification meta tag in index.html belongs to the URL-prefix Search Console property https://sofiapermits.site.je/. Keep it in future builds so Google can maintain ownership verification. Submit sitemap.xml from the property. Verification and sitemap submission do not guarantee that Google will index a page or rank it for a query.

Analytics uses the public GA4 web-stream measurement ID G-ZY40ZKWMKC in src/lib/analyticsConfig.js, belonging to the SofiaPermits website stream in the authorized Google account. It can be overridden at build time with VITE_GA_MEASUREMENT_ID. Set that variable to an empty or invalid value to disable the integration and hide consent controls. Measurement IDs and Google verification tokens are public identifiers; account passwords and FTP credentials must stay out of the source and public output.

The Google tag loads only after the visitor allows analytics. Consent is kept in localStorage, and the Analytics control supports later refusal. Refusal blocks future measurement and clears the accessible _ga cookies. All custom events have allowlisted parameters: search_submit has no search text; property_open has only map/search entry point; filter_change has counts; cluster_open has a size bucket. Page location is the canonical homepage and referrer is empty. Do not add cadastral IDs, addresses, coordinates, query text, filter values or document fields to events.

In the GA4 stream, keep Enhanced Measurement disabled so automatic search, history and outbound-link events do not bypass these limits. Google Signals and advertising personalization remain disabled. See privacy.html for the current visitor-facing explanation. The monthly registry workflow updates register data and does not change analytics or indexing files.

For static publishing, build with the intended measurement ID, set the FTP_HOST, FTP_USER and FTP_PASSWORD process environment variables, then run:

    python scripts/deploy_site_ftps.py --input dist

The publisher allowlists compiled assets, index.html, about.html, privacy.html, robots.txt, sitemap.xml and matching Google verification files. It ignores the PHP API, private files, schema and environment files copied into dist. Every uploaded file is retrieved and checked by size and SHA-256; index.html is switched last. Existing assets are retained.

## Listings page

Filters apply at once. The default order ranks only listings with at least eight comparable peers; differences of 60% or more follow because they need checking, and listings that cannot be compared come last. `min_discount` uses the same peer minimum.
