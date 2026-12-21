# Team responsibilities

The team allocates a quarter of the project to each member. The percentages describe the agreed division of responsibility. The requirement IDs map each area to the implementation and the checks its owner should be able to demonstrate.

| Team member | Share | Role | Requirements | Work to demonstrate |
| --- | ---: | --- | --- | --- |
| Alexeyenko Artyom | 25% | Technical lead and backend engineer | FR-01–07, API-01–05, SEC-01, SEC-09, SEC-14, VID-02–05, RT-01–03 | Trace the shared REST and GraphQL services, handle conflicts inside transactions, enforce ownership, stream protected video ranges and publish events after commit. Explain how requests stay within the SQL budget. |
| Veremeyev Ilya | 25% | Frontend engineer | FR-01–07, UI-01–05, SEC-05–07, VID-06–07, RT-04, FX-02 | Walk through the Next.js session, catalog and forms, keyboard navigation, player, progress, reconnecting counters, favorites and assistant screens. |
| Konyukhov Yaroslav | 25% | Data and security engineer | FR-03–04, FR-08, API-03, API-06, SEC-01–04, SEC-08, SEC-10–12, VID-01, AI-05, FX-02 | Explain migrations and constraints, demo data, Argon2id, sign-in limits, ownership checks, favorite uniqueness, analytics queries and embedding storage. |
| Akparov Dilshat | 25% | DevOps and AI engineer | DEP-01–04, QA-01–05, AI-01–07, SEC-13, FX-01–02, DOC-01 | Start a clean Compose stack, verify persistent volumes and CI steps, run the acceptance suite, rebuild the index and explain retrieval, model errors and the offline fallback. Own future HTTPS deployment (DEP-05). |

Everyone shares the proposal, architecture review, rehearsal and disclosure of AI use (DOC-02–05). The [weekly plan](PROPOSAL.md) gives the sequence. Each member should also be ready to trace a request outside their primary area.

## Evidence for GIT-01 and GIT-02

These assignments do not establish individual authorship. Use the [repository history](https://github.com/iitu-university/final-web/commits/main/), [merged pull requests](https://github.com/iitu-university/final-web/pulls?q=is%3Apr+is%3Amerged) and [assigned issues](https://github.com/iitu-university/final-web/issues) to verify each stage. A review needs approval from another member. A written allocation alone cannot certify those steps. Public deployment is pending a hosting decision.
