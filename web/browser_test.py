"""Run against the authenticated CI server; exercises the actual browser workflow."""
from pathlib import Path
from playwright.sync_api import sync_playwright

with sync_playwright() as playwright:
    browser = playwright.chromium.launch()
    context = browser.new_context(http_credentials={'username': 'admin', 'password': 'ci-only-password'}, viewport={'width': 1440, 'height': 1100})
    page = context.new_page()
    errors = []
    page.on('pageerror', lambda error: errors.append(str(error)))
    page.goto('http://127.0.0.1:8080/')
    page.wait_for_function("document.getElementById('version').textContent.includes('0.1.0')")
    page.locator('#file').set_input_files('demo-output/xjustiz_nachricht_beispiel_ersuchenSachentscheidung_mehrfach.xml')
    page.locator('#answer-form').wait_for(state='visible')
    page.locator('#settings').click()
    for field, value in {'sender_name': 'Beispielstadt', 'first_name': 'Mara', 'last_name': 'Beispiel', 'email': 'mara@example.invalid'}.items():
        page.locator(f'[name="{field}"]').fill(value)
    page.locator('#contact-form button[type=submit]').click()
    page.locator('#file-number').fill('AZ-Web-81')
    for selector in page.locator('.decision').all():
        selector.select_option(index=1)
    page.locator('#preview-answer').click()
    page.wait_for_function("document.getElementById('tab-answer').getAttribute('aria-selected')==='true'")
    page.frame_locator('#preview').get_by_text('Mara', exact=False).first.wait_for()
    with page.expect_download() as downloaded:
        page.locator('#export-xml').click()
    assert downloaded.value.suggested_filename == 'xjustiz_nachricht.xml'
    Path('artifacts').mkdir(exist_ok=True)
    page.screenshot(path='artifacts/enova-desktop.png', full_page=True)
    page.set_viewport_size({'width': 390, 'height': 844})
    page.screenshot(path='artifacts/enova-mobile.png', full_page=True)
    assert page.evaluate('document.documentElement.scrollWidth <= window.innerWidth')
    assert not errors, errors
    browser.close()
