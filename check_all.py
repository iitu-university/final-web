"""Acceptance checks for the first project milestone against a development stack."""

import os
from uuid import uuid4

import httpx

API_URL = os.getenv("API_URL", "http://localhost:8000")
WEB_URL = os.getenv("WEB_URL", "http://localhost:3000")
MAX_VIDEO_MB = int(os.getenv("MAX_VIDEO_MB", "50"))
PUBLIC = {
    ("GET", "/health"),
    ("GET", "/courses"),
    ("GET", "/courses/{id}"),
    ("GET", "/courses/{id}/lessons"),
    ("GET", "/stats/courses"),
    ("POST", "/auth/register"),
    ("POST", "/auth/login"),
    ("GET", "/graphql"),
    ("POST", "/graphql"),  # Transport is open; resolvers enforce permissions.
}


class Checks:
    def __init__(self):
        self.passed = 0
        self.total = 0

    def check(self, description, passed, fact):
        self.passed += bool(passed)
        self.total += 1
        print(f"{'ok' if passed else 'FAIL'} {description} ({fact})")

    def response(self, description, response, expected, code=None):
        code_matches = code is None or response.json().get("type", "").endswith(
            f"/{code}"
        )
        content_matches = (
            expected < 400
            or response.headers.get("content-type") == "application/problem+json"
        )
        self.check(
            description,
            response.status_code == expected and code_matches and content_matches,
            f"HTTP {response.status_code}; expected {expected}",
        )


def bearer(token):
    return {"Authorization": f"Bearer {token}"}


def unresolved_openapi_refs(document):
    def walk(value):
        if isinstance(value, dict):
            ref = value.get("$ref")
            if isinstance(ref, str) and ref.startswith("#/"):
                target = document
                for part in ref[2:].split("/"):
                    key = part.replace("~1", "/").replace("~0", "~")
                    if not isinstance(target, dict) or key not in target:
                        yield ref
                        break
                    target = target[key]
            for child in value.values():
                yield from walk(child)
        elif isinstance(value, list):
            for child in value:
                yield from walk(child)

    return sorted(set(walk(document)))


def run(checks, api, web):
    run_id = uuid4().hex[:12]
    password = f"{run_id}!stage-one"
    email = f"check-{run_id}@example.test"
    other_email = f"check-other-{run_id}@example.test"
    course_id = f"check-{run_id}"
    created = {
        "id": course_id,
        "title": "Проверочный курс",
        "description": "<script>alert(1)</script>",
        "credits": 3,
        "level": "beginner",
        "isElective": True,
    }
    graphql_path = "/graphql"

    def gql(query, headers=None):
        return api.post(graphql_path, headers=headers, json={"query": query})

    def register(address, secret=password):
        return api.post(
            "/auth/register",
            json={"email": address, "name": "Студент проверки", "password": secret},
        )

    health = api.get("/health")
    checks.check(
        "DEP-01 PostgreSQL health",
        health.status_code == 200 and health.json() == {"status": "ok"},
        health.status_code,
    )
    listing = api.get("/courses", params={"page_size": 1})
    checks.response("FR-01 catalog", listing, 200)
    checks.check(
        "FR-08 demo course count and pagination",
        len(listing.json()) == 1
        and int(listing.headers.get("X-Total-Count", "0")) >= 12,
        listing.headers.get("X-Total-Count"),
    )
    advanced = api.get("/courses", params={"level": "advanced"})
    checks.check(
        "FR-01 advanced level filter has demo data",
        advanced.is_success
        and bool(advanced.json())
        and all(course["level"] == "advanced" for course in advanced.json()),
        advanced.status_code,
    )
    checks.check(
        "API-05 catalog statement budget",
        int(listing.headers.get("X-SQL-Queries", "999")) <= 3,
        listing.headers.get("X-SQL-Queries"),
    )
    for params in (
        {"level": "x"},
        {"sort": "x"},
        {"page_size": 101},
        {"page": 0},
        {"level": "' OR '1'='1"},
    ):
        response = api.get("/courses", params=params)
        checks.response(f"FR-01/API-02 {params}", response, 422, "validation-error")
        if params.get("level") == "x":
            errors = response.json().get("errors", [])
            checks.check(
                "API-01 field errors",
                any(issue.get("field") == "level" for issue in errors),
                len(errors),
            )
    checks.response(
        "API-01 unsupported method",
        api.request("PATCH", "/courses"),
        405,
        "method-not-allowed",
    )
    checks.response(
        "FR-02 missing course",
        api.get(f"/courses/{course_id}"),
        404,
        "course-not-found",
    )
    good_cors = api.get("/courses", headers={"Origin": WEB_URL})
    checks.check(
        "SEC-08 browser can read count",
        good_cors.headers.get("access-control-allow-origin") == WEB_URL
        and "X-Total-Count"
        in good_cors.headers.get("access-control-expose-headers", ""),
        good_cors.status_code,
    )
    bad_cors = api.options(
        "/courses",
        headers={
            "Origin": "https://foreign.example",
            "Access-Control-Request-Method": "GET",
        },
    )
    checks.check(
        "SEC-08 rejects foreign origin",
        "access-control-allow-origin" not in bad_cors.headers,
        bad_cors.status_code,
    )

    openapi = api.get("/openapi.json").json()
    unresolved_refs = unresolved_openapi_refs(openapi)
    checks.check(
        "DOC-05 OpenAPI schema references resolve",
        not unresolved_refs,
        unresolved_refs or "all local references resolve",
    )
    routes = openapi["paths"]
    for template, operations in routes.items():
        for method in operations:
            operation = (method.upper(), template)
            if operation not in PUBLIC:
                response = api.request(operation[0], template.replace("{id}", "1"))
                checks.response(
                    f"QA-03 guest {operation[0]} {template}",
                    response,
                    401,
                    "authentication-required",
                )

    checks.response(
        "SEC-02 password length 14",
        register(f"short-{email}", "x" * 14),
        422,
        "validation-error",
    )
    checks.response(
        "SEC-02 password length 129",
        register(f"long-{email}", "x" * 129),
        422,
        "validation-error",
    )
    minimum_password = "x" * 15
    first = register(email.upper(), minimum_password)
    checks.response("FR-03 registration accepts length 15", first, 201)
    if first.status_code != 201:
        return
    student_token = first.json().get("access_token")
    checks.check(
        "FR-03 registration returns a session token",
        bool(student_token),
        "access_token",
    )
    if not student_token:
        return
    checks.response(
        "FR-03 case-insensitive duplicate email", register(email), 409, "email-taken"
    )
    student = bearer(student_token)
    me = api.get("/me", headers=student).json()
    checks.check(
        "FR-03 lowercase email and linked student",
        me["email"] == email and me["role"] == "student",
        me["role"],
    )

    second = register(other_email)
    checks.response("FR-03 another student", second, 201)
    other = bearer(second.json()["access_token"])
    other_id = api.get("/me", headers=other).json()["studentId"]
    own_id = me["studentId"]
    login = api.post(
        "/auth/login", data={"username": email, "password": minimum_password}
    )
    checks.response("FR-04 preserves form login from lab 9", login, 200)
    fake_address = f"check-rate-{run_id}@example.test"
    previous = api.post("/auth/login", json={"email": fake_address, "password": "bad"})
    invalid = api.post("/auth/login", json={"email": email, "password": "bad"})
    checks.check(
        "SEC-03 login denial is uniform",
        previous.status_code == invalid.status_code == 401
        and previous.json() == invalid.json(),
        invalid.status_code,
    )
    for _ in range(5):
        blocked = api.post(
            "/auth/login", json={"email": fake_address, "password": "bad"}
        )
    checks.response(
        "SEC-03 sixth failure is rate limited", blocked, 429, "rate-limited"
    )
    checks.check(
        "SEC-03 Retry-After",
        int(blocked.headers.get("Retry-After", "0")) > 0,
        blocked.headers.get("Retry-After"),
    )

    admin_email = "admin@example.test"
    admin_login = api.post(
        "/auth/login", json={"email": admin_email, "password": "admin"}
    )
    checks.response("FR-08 demo admin", admin_login, 200)
    admin = bearer(admin_login.json()["access_token"])
    checks.response(
        "SEC-01 student reads own profile",
        api.get(f"/students/{own_id}", headers=student),
        200,
    )
    checks.response(
        "SEC-01 student cannot read foreign profile",
        api.get(f"/students/{other_id}", headers=student),
        403,
        "forbidden",
    )
    checks.response(
        "SEC-01 admin can read student profile",
        api.get(f"/students/{own_id}", headers=admin),
        200,
    )
    checks.response(
        "SEC-01 student cannot list all enrollments",
        api.get("/enrollments", headers=student),
        403,
        "forbidden",
    )
    checks.response(
        "FR-07 student cannot create course",
        api.post("/courses", json=created, headers=student),
        403,
        "forbidden",
    )
    checks.response(
        "FR-07 admin creates course",
        api.post("/courses", json=created, headers=admin),
        201,
    )
    enrollment_id = None
    try:
        checks.response(
            "FR-07 duplicate course ID",
            api.post("/courses", json=created, headers=admin),
            409,
            "course-id-taken",
        )
        checks.response(
            "FR-07 client cannot set likes",
            api.post("/courses", json={**created, "likes": 8}, headers=admin),
            422,
            "validation-error",
        )
        course_path = f"/courses/{course_id}"
        checks.response(
            "FR-07 admin edits course",
            api.put(
                course_path,
                json={
                    field: value for field, value in created.items() if field != "id"
                },
                headers=admin,
            ),
            200,
        )
        lessons_path = f"{course_path}/lessons"
        draft_data = {
            "title": "Admin test lesson",
            "description": "A temporary lesson.",
            "durationSeconds": 65,
            "isPreview": False,
        }
        checks.response(
            "VID-02 student cannot create a draft",
            api.post(lessons_path, json=draft_data, headers=student),
            403,
            "forbidden",
        )
        draft = api.post(lessons_path, json=draft_data, headers=admin)
        checks.response("VID-02 admin creates draft", draft, 201)
        lesson_path = f"/lessons/{draft.json()['id']}"
        video_path = f"{lesson_path}/video"
        checks.check(
            "VID-02 public lesson list hides drafts",
            api.get(lessons_path).json() == [],
            lessons_path,
        )
        checks.check(
            "VID-02 admin lesson list includes drafts",
            api.get(lessons_path, headers=admin).json()[0]["hasVideo"] is False,
            lessons_path,
        )
        checks.response(
            "VID-04 draft has no video",
            api.get(video_path, headers=admin),
            404,
            "video-not-found",
        )
        checks.response(
            "VID-02 admin updates lesson",
            api.put(
                lesson_path,
                json={**draft_data, "position": 2, "isPreview": True},
                headers=admin,
            ),
            200,
        )
        checks.response(
            "VID-03 invalid file stays a draft",
            api.put(
                video_path,
                headers={**admin, "Content-Type": "video/mp4"},
                content=b"not a video",
            ),
            415,
            "unsupported-video-type",
        )
        megabyte = b"\x00\x00\x00\x18ftyp" + bytes(1024 * 1024 - 8)
        checks.response(
            "VID-03 rejects an oversized stream",
            api.put(
                video_path,
                headers=admin,
                content=(megabyte for _ in range(MAX_VIDEO_MB + 1)),
            ),
            413,
            "video-too-large",
        )
        checks.check(
            "VID-03 rejected upload does not publish draft",
            api.get(lessons_path).json() == [],
            lessons_path,
        )
        for signature in (b"\x00\x00\x00\x18ftyp", b"\x1a\x45\xdf\xa3"):
            uploaded = api.put(video_path, headers=admin, content=signature + bytes(28))
            checks.response("VID-03 upload or replace video", uploaded, 200)
            checks.check(
                "SEC-14 video response omits storage key",
                uploaded.json().get("hasVideo") is True
                and "videoKey" not in uploaded.json(),
                uploaded.json().get("videoType"),
            )
        public_lessons = api.get(lessons_path).json()
        checks.check(
            "VID-02 public list shows only lesson summary",
            len(public_lessons) == 1
            and set(public_lessons[0])
            == {"id", "position", "title", "durationSeconds", "isPreview"},
            public_lessons,
        )
        listed = api.get("/courses", params={"q": created["title"]}, headers=student)
        matching = next(row for row in listed.json() if row["id"] == course_id)
        checks.check(
            "VID-02/API-05 catalog aggregates published lessons",
            matching["lessonCount"] == 1
            and matching["durationSeconds"] == 65
            and int(listed.headers["X-SQL-Queries"]) <= 3,
            listed.headers["X-SQL-Queries"],
        )
        part = api.get(video_path, headers={**student, "Range": "bytes=0-9"})
        checks.check(
            "VID-04 signed-in preview with Range",
            part.status_code == 206
            and len(part.content) == 10
            and part.headers.get("content-range") == "bytes 0-9/32",
            part.status_code,
        )
        checks.response(
            "VID-04 range outside video",
            api.get(video_path, headers={**student, "Range": "bytes=100-"}),
            416,
            "range-not-satisfiable",
        )
        web_video = f"/api{video_path}"
        checks.response(
            "VID-04 frontend stream requires sign-in",
            web.get(web_video),
            401,
            "authentication-required",
        )
        checks.response(
            "SEC-07 upload rejects a foreign Origin",
            web.put(
                web_video,
                headers={
                    "Origin": "https://foreign.example",
                    "Cookie": f"session={admin_login.json()['access_token']}",
                },
                content=bytes(12),
            ),
            403,
            "forbidden",
        )
        admin_cookie = {"Cookie": f"session={admin_login.json()['access_token']}"}
        checks.response(
            "VID-06 same-origin upload through Next.js",
            web.put(
                web_video,
                headers={**admin_cookie, "Origin": WEB_URL},
                content=b"\x00\x00\x00\x18ftyp" + bytes(28),
            ),
            200,
        )
        via_web = web.get(web_video, headers={**admin_cookie, "Range": "bytes=-10"})
        checks.check(
            "VID-04 same-origin video proxy forwards Range",
            via_web.status_code == 206
            and len(via_web.content) == 10
            and via_web.headers.get("content-type") == "video/mp4",
            via_web.status_code,
        )
        checks.response(
            "VID-02 admin deletes lesson", api.delete(lesson_path, headers=admin), 204
        )
        checks.response(
            "VID-02 deleted lesson returns 404",
            api.get(lesson_path, headers=admin),
            404,
            "lesson-not-found",
        )
        cascade = api.post(lessons_path, headers=admin, json=draft_data)
        checks.response("VID-02 create lesson for course deletion", cascade, 201)
        cascade_path = f"/lessons/{cascade.json()['id']}"
        checks.response(
            "VID-03 upload before course deletion",
            api.put(
                f"{cascade_path}/video",
                headers=admin,
                content=megabyte[:32],
            ),
            200,
        )
        like_path = f"/courses/{course_id}/like"
        first_like = api.post(like_path, headers=student)
        checks.response("FR-02 signed-in like", first_like, 200)
        repeated = gql(
            f'mutation {{ likeCourse(id: "{course_id}") {{ course {{ likes }} }} }}',
            student,
        )
        other_like = api.post(like_path, headers=other)
        replay_course = (
            (repeated.json().get("data") or {}).get("likeCourse") or {}
        ).get("course") or {}
        like_counts = (
            first_like.json().get("likes"),
            replay_course.get("likes"),
            other_like.json().get("likes"),
        )
        checks.check(
            "FR-02 one like per account across REST and GraphQL",
            like_counts == (1, 1, 2),
            like_counts,
        )
        removed = api.delete(like_path, headers=student)
        repeated_remove = api.delete(like_path, headers=student)
        restored = api.post(like_path, headers=student)
        like_counts = tuple(
            response.json().get("likes")
            for response in (removed, repeated_remove, restored)
        )
        checks.check(
            "FR-02 remove and restore own like", like_counts == (1, 1, 2), like_counts
        )
        entry = {"studentId": own_id, "courseId": course_id}
        checks.response(
            "SEC-01 cannot enroll another student",
            api.post("/enrollments", json=entry, headers=other),
            403,
            "forbidden",
        )
        checks.response(
            "FR-02 missing course during enrollment",
            api.post(
                "/enrollments",
                json={**entry, "courseId": "course-that-is-missing"},
                headers=student,
            ),
            404,
            "course-not-found",
        )
        enrolled = api.post("/enrollments", json=entry, headers=student)
        checks.response("FR-02 enroll", enrolled, 201)
        enrollment_id = enrolled.json()["id"]
        checks.response(
            "FR-02 duplicate enrollment",
            api.post("/enrollments", json=entry, headers=student),
            409,
            "already-enrolled",
        )
        checks.response(
            "FR-07 enrolled course cannot be deleted",
            api.delete(f"/courses/{course_id}", headers=admin),
            409,
            "course-has-enrollments",
        )

        graph = gql(
            f'{{ student(id: "{own_id}") {{ enrollments {{ course {{ id }} }} }} }}',
            student,
        )
        received = (
            graph.json().get("data", {}).get("student", {}).get("enrollments", [])
        )
        checks.check(
            "FR-05 enrollment visible in GraphQL",
            any(row["course"]["id"] == course_id for row in received),
            len(received),
        )
        checks.check(
            "SEC-01 GraphQL owner check",
            bool(
                gql(f'{{ student(id: "{own_id}") {{ id }} }}', other)
                .json()
                .get("errors")
            ),
            "foreign student",
        )
        checks.check(
            "SEC-01 GraphQL admin check",
            bool(
                gql(
                    f'{{ course(id: "{course_id}") {{ enrollments {{ id }} }} }}',
                    student,
                )
                .json()
                .get("errors")
            ),
            "enrollment list",
        )
        checks.check(
            "SEC-01 GraphQL anonymous check",
            bool(gql("{ me { id } }").json().get("errors")),
            "me",
        )
        mutation = f'mutation {{ enroll(input: {{ studentId: "{own_id}", courseId: "{course_id}" }}) {{ userErrors {{ code }} }} }}'
        graph_errors = (
            gql(mutation, student)
            .json()
            .get("data", {})
            .get("enroll", {})
            .get("userErrors", [])
        )
        checks.check(
            "API-04 GraphQL shares business error codes",
            graph_errors == [{"code": "already-enrolled"}],
            graph_errors,
        )
        aliases = (
            "{ "
            + " ".join(f"c{i}: courses(limit: 1) {{ id }}" for i in range(11))
            + " }"
        )
        checks.check(
            "SEC-09 GraphQL aliases limit",
            bool(gql(aliases).json().get("errors")),
            "11 aliases",
        )
        deep = "{ enrollments { course { enrollments { course { enrollments { course { id } } } } } } }"
        checks.check(
            "SEC-09 GraphQL depth limit",
            bool(gql(deep, admin).json().get("errors")),
            "nested courses",
        )

        detail = web.get(f"/courses/{course_id}")
        checks.check(
            "SEC-05 course text is escaped",
            detail.is_success
            and "&lt;script&gt;alert(1)&lt;/script&gt;" in detail.text,
            detail.status_code,
        )
        checks.response(
            "FR-06 foreign enrollment deletion denied",
            api.delete(f"/enrollments/{enrollment_id}", headers=other),
            403,
            "forbidden",
        )
        checks.response(
            "FR-06 owner can cancel",
            api.delete(f"/enrollments/{enrollment_id}", headers=student),
            204,
        )
        checks.response(
            "FR-06 repeated cancellation",
            api.delete(f"/enrollments/{enrollment_id}", headers=student),
            404,
            "enrollment-not-found",
        )
        enrollment_id = None
    finally:
        if enrollment_id is not None:
            api.delete(f"/enrollments/{enrollment_id}", headers=admin)
        checks.response(
            "FR-07 remove temporary course",
            api.delete(f"/courses/{course_id}", headers=admin),
            204,
        )

    checks.response(
        "FR-07 course deletion removes its lessons",
        api.get(cascade_path, headers=admin),
        404,
        "lesson-not-found",
    )
    for path in ("/", "/login"):
        response = web.get(path)
        csp = response.headers.get("content-security-policy", "")
        checks.check(
            f"SEC-06 HTML headers {path}",
            response.is_success
            and "'nonce-" in csp
            and "'unsafe-inline'" not in csp
            and "object-src 'none'" in csp
            and "media-src 'self'" in csp
            and "base-uri 'self'" in csp
            and "frame-ancestors 'none'" in csp
            and response.headers.get("x-content-type-options") == "nosniff"
            and response.headers.get("referrer-policy")
            == "strict-origin-when-cross-origin",
            response.status_code,
        )
    missing_page = web.get(f"/courses/{course_id}")
    checks.check(
        "UI-01 missing course page returns 404",
        missing_page.status_code == 404 and "Course not found" in missing_page.text,
        missing_page.status_code,
    )
    protected = web.get("/my-courses")
    checks.check(
        "FR-04 guest redirect preserves destination",
        protected.is_redirect
        and "next=%2Fmy-courses" in protected.headers.get("location", ""),
        protected.status_code,
    )


def main():
    checks = Checks()
    try:
        with (
            httpx.Client(base_url=API_URL, timeout=10) as api,
            httpx.Client(base_url=WEB_URL, timeout=10) as web,
        ):
            run(checks, api, web)
    except (httpx.HTTPError, KeyError, TypeError, ValueError, AttributeError) as error:
        checks.check(
            "acceptance run reached all scenarios", False, type(error).__name__
        )
    print(f"{checks.passed} of {checks.total} as expected")
    return 0 if checks.total and checks.passed == checks.total else 1


if __name__ == "__main__":
    raise SystemExit(main())
