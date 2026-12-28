"""Run against a locally started server. External calls are deliberately mocked."""

import os
from urllib.parse import urlsplit
from playwright.sync_api import sync_playwright


def main():
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(
            executable_path=os.environ.get("CHROMIUM_PATH")
        )
        page = browser.new_page()
        paths, errors = [], []
        page.on("pageerror", lambda error: errors.append(str(error)))

        def route(request):
            url = urlsplit(request.request.url)
            paths.append((url.hostname, url.path))
            if url.hostname != "127.0.0.1":
                request.abort()
            elif url.path == "/api/blast":
                request.fulfill(json={"rid": "EXAMPLE"})
            elif url.path == "/api/structure-matches":
                request.fulfill(status=502, json={"detail": "Test response"})
            else:
                request.continue_()

        page.route("**/*", route)
        page.goto("http://127.0.0.1:8113/")
        page.click("#pair")
        page.click("#example")
        assert not page.is_checked("#consent")
        page.click("#analyze")
        page.locator(".mutation-track").wait_for()
        assert page.locator("#profiles > article").count() == 2
        assert all(host == "127.0.0.1" and "3dmol" not in path for host, path in paths)
        assert [path for _, path in paths if path.startswith("/api/")] == [
            "/api/workspace"
        ]

        page.clock.install()
        page.check("#consent")
        with page.expect_response("**/api/blast"):
            page.click("#analyze")
        page.uncheck("#consent")
        page.clock.fast_forward(70000)
        assert page.locator("#output").is_hidden()
        assert page.locator("#profiles > article").count() == 0
        assert [path for _, path in paths if path.startswith("/api/blast")] == [
            "/api/blast"
        ]
        page.check("#consent")
        page.fill("#dna-a", "ATGGCTTAA")
        assert not page.is_checked("#consent")
        page.click("#single")
        page.click("#analyze")
        page.locator("#profiles > article").wait_for()
        assert page.locator("#profiles > article").count() == 1
        assert page.locator("#profiles pre").first.inner_text() == "MA"
        assert not errors
        browser.close()
        print(
            "Browser consent, cancellation, report clearing and profile isolation passed (mock providers)"
        )


if __name__ == "__main__":
    main()
