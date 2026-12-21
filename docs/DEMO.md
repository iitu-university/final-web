# Seven-minute defense demo

## Before the clock starts

Run the [local setup](../README.md#start-locally) with `AI_MODE=mock`. Verify that the three services are healthy and keep a successful terminal run of `python check_all.py` available. Have [sample.mp4](../api/seed/sample.mp4) ready in the file chooser. Use three isolated browser profiles so sign-ins do not replace each other. Sign in shortly before presenting because sessions last 15 minutes.

- **A** starts as a guest at [Courses](http://localhost:3000/courses). Prepare an unused email and a password of at least 15 characters.
- **B** signs in as `artem@example.test` with `artem`. Open [Advanced Web Technology](http://localhost:3000/courses/advanced-web-technology) and wait for **online**.
- **C** signs in as `admin@example.test` with `admin`. Open [Manage courses](http://localhost:3000/admin/courses).

## Live run

| Time | Action | Expected result |
| --- | --- | --- |
| 0:00–0:35 | In A, filter by advanced level. Open **Advanced Web Technology** by clicking its card. Point to the three lesson summaries and **Similar courses**. Click a locked lesson. | Guests see the outline and related courses. Sign-in opens with a return path. |
| 0:35–1:15 | Click **Create an account**. Enter a name, a fresh email and a 15–128 character password. Submit. Open the course again if necessary. | The new student is signed in immediately. The preview is available and the second lesson requires enrollment. |
| 1:15–2:00 | Keep B visible. In A press **Enroll**, return to the course and click the heart. Click again to remove the like. | B shows one more enrollment and a rise and fall in likes without a manual reload. The like control keeps its width. |
| 2:00–2:55 | In A choose **Start**. Play the clip, seek to about three seconds, press **Mark completed**, then open **My courses** and select **Continue**. | The player seeks. Progress reads one of three or 33%. Continue opens **Querying the catalog**, the next incomplete lesson. |
| 2:55–3:35 | Save the course with the bookmark. Visit **Favorites**, remove the bookmark and return to **My courses**. Confirm **Cancel enrollment**, then re-enroll on the course page. | The private list empties. B sees the enrollment count change. The earlier completion returns after re-enrollment. |
| 3:35–4:55 | In C create **A sample workshop** with a unique slug such as `sample-workshop-1`. Choose **Lessons**, enter **First session**, set seconds to 8 and enable preview. Click **Create lesson**, expand **Upload video**, select the bundled MP4 and submit. | The draft first says **No video (draft)**. It then shows the file size and **Replace video**. A signed-in student can open the preview without enrolling. |
| 4:55–5:25 | In C open [Analytics](http://localhost:3000/admin/analytics). Expand **Daily counts** and scroll to the rankings. | The chart and table cover 30 UTC days. Course totals, likes and completed lessons are visible. A student cannot open this dashboard. |
| 5:25–6:40 | In A open [Assistant](http://localhost:3000/assistant). Run the searches below, request recommendations for `web development`, then ask `Which course covers PostgreSQL indexes?` and the unrelated question below. | Search returns linked courses. Recommendations exclude active enrollments. The answer links to **Advanced Database Theory**. The unrelated question has no sources. |
| 6:40–7:00 | Show the result of the acceptance run and open [the architecture diagram](ARCHITECTURE.md#request-paths). | The final line reports all checks passed. Explain that the demo ran in offline mock mode. |

## Search examples

The first three terms are absent from the corresponding course descriptions. The offline model normalizes a small set of synonyms before hashing. Live results depend on the selected embedding model.

| Mode | Input | Expected on the mock seed |
| --- | --- | --- |
| Search | `containerization` | Docker and Compose |
| Search | `versioning` | Teamwork with Git |
| Search | `optimization` | Operations Research |
| Ask a question | `How do I tune a violin?` | There are no suitable courses in the catalog |

If asked to demonstrate recovery, restart only the local API with `docker compose restart api` while B is open. The indicator should switch to reconnecting and return to online with refreshed counts. After the demo, delete only the temporary workshop, remove the new student's enrollment and sign out.

## Offline fallback

Open the local files directly if the browser or network becomes unavailable. These images were captured in the isolated development stack. Its upload limit was 2 MiB for the automated checks. The default local limit is 50 MiB.

| Scenario | Screenshots |
| --- | --- |
| Guest and registration | [Catalog](screenshots/catalog.png) · [Course outline](screenshots/guest.png) · [Registration](screenshots/registration.png) |
| Study and live counters | [Course page](screenshots/course.png) · [Player after seeking](screenshots/lesson.png) · [My courses](screenshots/library.png) |
| Extra features | [Favorites](screenshots/favorites.png) · [Similar courses](screenshots/similar.png) · [Analytics](screenshots/analytics.png) |
| Admin | [Lesson management](screenshots/admin.png) · [Successful upload](screenshots/upload.png) |
| Assistant | [Search](screenshots/search.png) · [Recommendations](screenshots/advice.png) · [Answer and source](screenshots/answer.png) |

## Remaining 13 minutes

During the five-minute architecture section, Artyom traces a committed enrollment through the socket, Ilya shows the protected player request, Yaroslav explains the ownership rule and Dilshat explains the index and the search threshold. Use the [decision table](ARCHITECTURE.md#decisions-and-alternatives). Leave eight minutes for questions. Each person should be able to explain a different layer and make a small change.
