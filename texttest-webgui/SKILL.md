---
name: texttest-webgui
description: Approval-test a web application through its HTML user interface with TextTest - a Python test rig drives a real browser with Selenium (headless by default), each test is a short use-case script of user actions, the rig saves the page's HTML at checkpoints, and html2ascii prints each page as ASCII art that TextTest compares. Use when testing a web front end (Vue, React, Angular, plain HTML) end to end with TextTest, including a server-rendered web application (Spring MVC/Thymeleaf, Django, Rails, ASP.NET MVC, PHP) started by the rig for each test; when writing the rig, step definitions and use_case.py files; when setting up collate_file / collate_script for *_page.html; when tuning what html2ascii shows (--ignore, --icons, --modals, --show-invisible); when a page printout shows hidden elements, misses typed text, or differs between runs (a wait that's too short, servers sharing a cache or rate limit); when testing autocomplete suggestion lists; or when watching a test run slowly in a visible browser. The services behind the GUI are texttest-microservices / texttest-mock-http; printers in general are texttest-design.
---

# Test a web GUI by printing its pages as text

A web page is hard to diff as HTML: the markup is full of framework attributes, CSS classes and
generated ids that change for reasons nobody cares about, and a pixel screenshot is worse. The
approach here:

1. A **test rig** starts a real browser with Selenium and opens the application.
2. Each test is a **use case**: a few lines of Python saying what a user does ("enter contact
   details", "submit the newsletter form", "wait for the response"), built from **step
   definitions** the rig provides.
3. At **checkpoints** (at least at the start and the end) the rig saves the browser's current HTML
   to `<checkpoint>_page.html`.
4. TextTest **collates** each `*_page.html` through **html2ascii**, which prints the page as ASCII
   art showing what a user sees. That printout is what gets approved and compared.

A person approves the first printout after looking at the real page; from then on any visible
change to the page shows up as a readable diff.

This is also the level to test a **server-rendered web application** at (Spring MVC with
Thymeleaf, Django, Rails, ASP.NET MVC with Razor), where the server sends whole HTML pages and the
browser is the only client. Don't test it by recording its HTTP traffic instead
(texttest-mock-http): that's the same use cases written as form posts, with markup as the results
(texttest-design, "Choose the interface each suite tests through"). "A server-rendered application:
start it from the rig" below shows how the rig runs one.

The general mechanics (config, `collate_file`/`collate_script`, running, approving) are in
**texttest-commandline**; what a printer should and shouldn't show is in **texttest-design**. The
services behind the GUI are **texttest-microservices** (several services) or **texttest-mock-http**
(one).

## Worked examples

[emilybache/spring-petclinic](https://github.com/emilybache/spring-petclinic/tree/main/src/test/texttest) (`src/test/texttest/gui`, app `gui`): Spring PetClinic, a
Spring Boot application whose server renders Thymeleaf pages, with a rig that starts the
application for each test and drives headless Edge. Eight tests: the welcome page, and use cases
that find, add and fail to add owners and pets, book a visit, and open the error page. It also has
a MariaDB version. See "A server-rendered
application: start it from the rig" below.

[emilybache/opensourcepos](https://github.com/emilybache/opensourcepos/tree/texttest_demo/texttest) (`texttest/`, app `ospos`, branch `texttest_demo`): Open Source
Point of Sale, a PHP (CodeIgniter 4) application with server-rendered pages, jQuery and Bootstrap,
on MariaDB. The rig gives each test its own database and its own `php spark serve` on a free port,
and drives headless Edge. Eight tests in two suites: `smoke` (the login page, logging in) and
`shop` (sales on the till: scanning, searching for an item by name, changing a quantity, split
payments, selling to a customer), each saving the pages it names (`register_page`,
`receipt_page`) and the database changes. The scenarios are written up for a shop's staff in
[`docs/texttest-scenarios.md`](https://github.com/emilybache/opensourcepos/blob/texttest_demo/docs/texttest-scenarios.md). The points it adds are in "Step
definitions", "Suggestion lists" and "A server-rendered application" below.

[texttest/BeeFriendly](https://github.com/texttest/BeeFriendly): a Vue.js front end
(`bee-friendly-ui`, Vite dev server on `localhost:3000`) over several Python Flask services, with a
garden quiz ("how good is your garden for bees?") and a newsletter sign-up. The GUI tests are in
`texttest/` (app name `bee`), with two tests:
- `Newsletter`: type a name and email, submit, wait for the greeting.
- `ScoreGarden`: choose a garden size, tick a flower, submit, wait for the score.

The services and the front end are started by hand before the tests run (the repository README says
how); the tests don't start them. `start_texttest.bat` makes the venv and opens the GUI. The examples
below come from it.

```
texttest/
  config.bee             executable, collation, filters (Windows paths)
  config.bee.posix       overrides the interpreter and html2ascii paths
  testsuite.bee          Newsletter, ScoreGarden
  fixture.py             the rig: opens the browser, runs use_case.py, closes
  step_definitions.py    what a user can do, in the application's words
  Newsletter/
    use_case.py          this test's actions
    start_page.bee       the page before anything happened (html2ascii output)
    end_page.bee         the page at the end
    stdout.bee, stderr.bee
```

## The use case: one test, in the user's words

```python
# Newsletter/use_case.py
from step_definitions import *

enter_contact_details("Charles Darwin", "charles@example.com")
submit_newsletter()
wait_for_newsletter_response()
```

The config copies it into the sandbox (`copy_test_path:use_case.py`), and the rig runs it with
`exec` after opening the page:

```python
# fixture.py
def run_client(url):
    import step_definitions
    step_definitions.setup(url)
    try:
        if os.path.isfile("use_case.py"):
            exec(compile(open("use_case.py").read(), "use_case.py", 'exec'))
    finally:
        step_definitions.close()

if __name__ == "__main__":
    run_client("http://localhost:3000/")
```

- **Use cases say what, step definitions say how.** Element ids, Selenium calls and waits all live in
  `step_definitions.py`. When the page's markup changes, one step definition changes, not every
  test. Name steps after what the user does, not after the widget.
- **The `finally` matters**: `close()` saves the end page even when a step fails, so a failing test
  shows the page as it was when it went wrong, and the browser is always closed.
- **A test with no `use_case.py`** just opens the page and prints it: a cheap smoke test.

## Step definitions

From `step_definitions.py`:

```python
def setup(url):
    global driver
    delay = float(os.getenv("USECASE_REPLAY_DELAY", "0"))
    options = webdriver.ChromeOptions()
    if delay:
        options.add_argument("--start-maximized")     # someone wants to watch
    else:
        options.add_argument("--headless=new")
    options.set_capability('goog:loggingPrefs', {'browser': 'ALL'})
    driver = webdriver.Chrome(options=options)
    driver.get(url)
    print_html_page("start_page")

def print_html_page(page_name):
    with open(f"{page_name}.html", "w", encoding="utf-8") as f:
        f.write(driver.page_source)

def enter_contact_details(name, email):
    driver.find_element(By.ID, "newsletter_name").send_keys(name)
    driver.find_element(By.ID, "newsletter_email").send_keys(email)

def submit_newsletter():
    driver.find_element(By.ID, "newsletter_submit").click()

def wait_for_newsletter_response():
    WebDriverWait(driver, 10).until_not(
        EC.text_to_be_present_in_element((By.ID, "newsletter_greeting"), "Loading..."))

def close():
    print_html_page("end_page")
    driver.quit()
```

### Finding and using elements

- **Find elements by stable ids** the developers put there for the purpose (`id`, or a
  `data-test-id` attribute), not by CSS classes or XPaths into the layout. Ask for ids to be added
  to the front end where they're missing: that's a small change that makes the tests far less brittle.
  For things that move or have no id (each flower in the quiz), build the id from data:
  `By.ID, f"label_{flower}"`.
- **Click what a user clicks.** BeeFriendly's flower checkboxes are hidden by CSS and the user clicks
  the label, so `select_flowers` clicks `label_<flower>`; clicking the hidden `<input>` fails with
  "element not interactable". Dropdown widgets do the same: bootstrap-select hides the `<select>`
  and shows a button and a list, so OSPOS's `_choose_from_menu` clicks
  `button[data-id="<select id>"]` and then the list entry.
- **Don't `clear()` a field the page watches for changes.** Selenium's `clear()` fires a `change`
  event. OSPOS's register submits a cart line on every change, so clearing the quantity box
  reloaded the page with the box empty, and typing the new quantity then failed with
  `StaleElementReferenceException`. Do what the user does: click the box (OSPOS's selects its
  value on click) and type over it.
- **Use cases name things as the scenarios do; steps translate.** A cashier's scenario says "scan
  Coffee Beans 250g", but the register wants the item number a barcode scanner sends. OSPOS's rig
  reads each item's name and number from the test's starting data after loading it and gives the
  map to `setup()`, and `scan_item("Coffee Beans 250g")` types the number. An unknown name fails
  the step with the names it knows, and so does a name two items share. The use cases then read
  like the scenarios, and a test's data can change numbers without touching them.
- **`from step_definitions import *` exports every public name**, so in OSPOS the browser is a
  module variable `setup()` sets (no step takes it as an argument), and helpers that aren't user
  actions start with `_`, which keeps them out of the use cases' namespace.

### Waiting for the application

- **Wait for the application, never `sleep`.** After an action that calls a server, wait for the
  page to show it's done: here the "Loading..." text going away. Without the wait the end page is
  captured mid-request and the test fails at random. Give waits a timeout well above the slowest
  normal response (BeeFriendly's started at 1 second and timed out on a machine running all the
  services; 10 to 30 seconds is usual), and on timeout write something to stderr before raising, so
  the failure says which wait it was.
- **After a form post, wait for the next page, not for an element.** In a server-rendered
  application most actions submit a form and the browser loads a whole new page, which can contain
  the same ids as the old one, so waiting for an element to be present returns at once, on the old
  page. Take an element of the old page before the action, then wait for it to go stale and for the
  new page to finish loading (OSPOS's
  [`step_definitions.py`](https://github.com/emilybache/opensourcepos/blob/texttest_demo/texttest/step_definitions.py)):
  ```python
  def _wait_for_next_page(element_on_old_page):
      wait = WebDriverWait(driver, PAGE_LOAD_TIMEOUT_SECONDS)
      wait.until(expected_conditions.staleness_of(element_on_old_page))
      wait.until(lambda d: d.execute_script("return document.readyState") == "complete")

  def scan_item(name):
      item_field = driver.find_element(By.ID, "item")
      item_field.clear()
      item_field.send_keys(_item_number(name) + Keys.ENTER)
      _wait_for_next_page(item_field)
  ```

#### Suggestion lists, and text for screen readers

A search box that suggests matches as you type (jQuery UI's autocomplete, in OSPOS's register) is
worth a checkpoint of its own: the suggestions are what the user chooses from. From OSPOS's
`FindItemByName`, which types "coffee":
```
© 2010 - 2026 ·opensourcepos.org->  · 3.4.5-dev -dev->
- Coffee Beans 250g
- Coffee Mug
2 results are available, use up and down arrow keys to navigate.
```
- **The list prints after the footer**: jQuery UI adds it at the end of `<body>` and positions it
  with CSS, and html2ascii prints in document order.
- **The last line is for screen readers.** jQuery UI announces the number of suggestions in a
  `<div role="status">` with the class `ui-helper-hidden-accessible`, which a stylesheet hides, so
  html2ascii prints it. It's worth keeping: it checks how many suggestions there are, and what a
  blind user is told. (To leave it out, `--ignore ui-helper-hidden-accessible`.)
- **It's written a moment after the list appears**, so a step that waits only for the list saves
  the page before it, now and then: the test failed in two of its first seven runs. Wait for
  the last thing that changes, not the first. Selenium's `.text` is empty for hidden elements, so
  read `textContent`:
  ```python
  def _type_search(search_field, text):
      search_field.click()          # clears the box's "Start typing" prompt, as for a user
      search_field.send_keys(text)
      wait = WebDriverWait(driver, PAGE_LOAD_TIMEOUT_SECONDS)
      # Each search box has its own list, so wait for any of them, not the first.
      wait.until(expected_conditions.visibility_of_any_elements_located(
          (By.CSS_SELECTOR, "ul.ui-autocomplete")))
      wait.until(lambda d: _screen_reader_announcement() != "")

  def _screen_reader_announcement():
      return "".join(region.get_attribute("textContent").strip()
                     for region in driver.find_elements(By.CSS_SELECTOR, "div[role='status']"))
  ```
- **Every autocomplete on the page has its own hidden list**, and `visibility_of_element_located`
  checks only the first element matching the selector. In OSPOS that's the item box's list, so the
  same wait timed out for the customer box until it used `visibility_of_any_elements_located`.
- **Search for something with several matches.** "mug" matched one item; "coffee" shows the user
  choosing between two, which is the point of the checkpoint.

### The browser

- **Headless by default, visible when asked.** The rig shows a maximised browser instead of a
  headless one when `USECASE_REPLAY_DELAY` is set, so a person can watch a failing test. TextTest
  sets that variable from the "Replay pause (sec)" option (`-delay` on the command line) **only for
  tests that have a `usecase.<app>` file**, and BeeFriendly's tests have `use_case.py` instead, so
  `-delay` alone does nothing there. Set the variable yourself for one run (`USECASE_REPLAY_DELAY=1
  texttestc ...`), or give the tests an empty `usecase.<app>` file if `-delay` should work. (From
  `default/sandbox.py`; not tried.) On Windows these aren't quite the same: only `-delay` stops
  TextTest starting the test with hidden windows (`virtual_display_hide_windows` defaults to true).
  Chrome is started by chromedriver, so it's probably unaffected, but check that the browser shows.
  (BeeFriendly's rig doesn't pause between steps; uitext's helpers, below, sleep that long before
  each action.)
- **Fix the window size, in both modes.** BeeFriendly's rig sets none when headless (Chrome's
  default) and maximises when visible, so a responsive page can lay out differently when watched,
  and on another machine or CI agent. Give both the same size, e.g.
  `options.add_argument("--window-size=1920,1080")` instead of `--start-maximized`, as uitext's
  helpers do.
- **Chrome and its driver** come from Selenium Manager: the first run downloads a matching Chrome for
  Testing if Chrome isn't installed, so that run is slower and needs the network.
- **Edge works the same way** (tried with Edge 159 on Windows, Selenium 4.55): `webdriver.EdgeOptions()`
  and `webdriver.Edge(...)`, the same `--headless=new` and `--window-size` arguments, and
  `ms:loggingPrefs` instead of `goog:loggingPrefs` for the console log. Selenium Manager downloads
  `msedgedriver`; Edge itself must be installed. Prefer a browser that's on the CI machines too.
  GitHub's Ubuntu 22.04 and 24.04 and Windows Server 2025 runner images include both Chrome and
  Edge (with their drivers), so either works there (from the runner image lists, December 2026;
  the Ubuntu 26.04 image not checked). Edge on Linux is still untried (see "Known gaps").

## Saving pages and printing them

The rig writes `<name>_page.html`; the config collates each one through html2ascii:

```
# config.bee
home_operating_system:nt
executable:${TEXTTEST_HOME}/texttest/fixture.py
interpreter:${TEXTTEST_HOME}/venv/Scripts/python.exe
copy_test_path:use_case.py

[collate_file]
*_page:*_page.html

[collate_script]
*_page:${TEXTTEST_HOME}/venv/Scripts/html2ascii.exe

[run_dependent_text]
*_page:client-id
*_page:\.[^.]+(\.jpg){REPLACE \1}
```
```
# config.bee.posix
interpreter:${TEXTTEST_HOME}/venv/bin/python

[collate_script]
*_page:${TEXTTEST_HOME}/venv/bin/html2ascii
```

- **`home_operating_system:nt`** is what makes `config.bee.posix` load on macOS and Linux
  (texttest-versions, "Versions TextTest adds by itself").
- **The wildcard pair** makes every `<name>_page.html` the rig writes into a result file
  `<name>_page.<app>`, so adding a checkpoint needs no config change.
- **One config for every platform**: when the rig's packages are in a uv project, run html2ascii
  with `uv run`, which finds the right script on each platform, so no `.posix` file is needed:
  `*_page:uv run --quiet --project ${TEXTTEST_ROOT}/.. html2ascii` (tried on Windows only).
- **html2ascii is a console script of the `uitext` package** (`pip install uitext`, here through
  `requirements.txt` into the venv). uitext declares no dependencies but imports Selenium on load,
  so install `selenium` too (the rig needs it anyway). The path differs between Windows (`Scripts/html2ascii.exe`)
  and POSIX (`bin/html2ascii`). Keep the difference in `config.<app>.posix`.
- **Filter what changes between runs** in the printout: here a client id and the content hash Vite
  puts in asset file names (`azalea_banner.4f2a1c.jpg` → `azalea_banner.jpg`).
- **Choose checkpoints deliberately.** Start and end are the minimum. Add one after a step whose
  intermediate state matters (a validation message, a dialog that then closes), e.g.
  `print_html_page("after_submit_page")`. More pages means more to read when the layout changes.
- **Or let each use case choose all its checkpoints**, named after what the page shows. OSPOS's rig
  saves no page itself; a use case calls `print_page("register")` just before completing a sale
  and `print_page("receipt")` after, writing `register_page.html` and `receipt_page.html`. The
  sales tests don't save the login page every test goes through, and the same page has the same
  result name in every test, so a layout change fails `receipt_page` everywhere at once. The cost:
  a step that fails saves no page, so add a `finally` in the rig that saves one
  (`failure_page`) if you need to see where it stopped.

What the printout looks like (`ScoreGarden/end_page.bee`):

```
Image 'azalea_banner.jpg'

Bee Friendly
============

We all need more flowers and pretty insects in our lives. Use this page to assess how best to help our small furry flying friends.

How good is your garden for bees?
=================================

Size of garden:
Dropdown (Please select one, Windowbox, Balcony, Small < 15 m2, Medium < 50 m2, Large < 100 m2, Extra Large > 100 m2)
Check all the flowers that are blooming:
[ ] Azalea
[ ] Daisy
...
Button 'Submit'
Your score: Top marks! Bees love your balcony garden.

Sign up for our newsletter!
===========================

Name: === ===
Email: === ===
Button 'Submit'
```

### What html2ascii prints

From uitext 1.4.0:

| HTML | Printed as |
|---|---|
| `<h1>`–`<h4>` | the text, underlined with `=`, with a blank line before |
| `<p>`, `<div>`, `<br>` | line breaks; text runs are joined and their whitespace collapsed |
| `<b>` | `*bold*` |
| `<a>` | `text->` |
| `<nav>` | `(Navigation: ... )` |
| `<ul>`/`<li>` | `- item`, nested items indented |
| `<img>` | `Image '<file name of src>'` |
| `<button>` | `Button 'Submit'` |
| `<input type=submit/button>` | `Button '<value>'`, plus ` (submit)` |
| text-like `<input>` | `=== ===`, or `=== _<placeholder>_ ===`; ` (password)` for passwords |
| checkbox / radio | `[ ] ` / `( ) ` |
| `<select>` | `Dropdown (option, option, ...)`, all options in order |
| `<textarea>` | a box drawn with `==========` lines |
| `<table>` | a grid, `<thead>`/`<th>` rows as a header between `___` lines |
| `<i class="fa-...">`, Kendo `k-i-...`, `icon-...` classes | `:fa-trash:` |
| `<dialog open>` | the dialog only (see below) |
| `<script>`, `<style>`, `<noscript>`, `<head>` | nothing |

Options, given on its command line:
- `--ignore class1,class2`: leave out elements with these CSS classes and everything inside them
  (spinners, cookie banners, version footers, ads, a live clock).
- `--icons class1,class2`: print these classes (or element ids) as `:name:` icons, for icon sets
  other than Font Awesome and Kendo.
- `--modals class1,class2`: a **`<div>`** with one of these classes is a modal dialog (the class on
  any other element is ignored). When one is in the page, **only the dialog is printed**, between
  `____ Modal dialog ____` lines, as a user sees only the dialog; printing stops at the end of the
  *first* one, so a second dialog, or anything after the first, never shows. Same for an open
  `<dialog>`.
- `--show-invisible`: print hidden elements too (see below).
- Several files at once print one after the other, each under a `--- <name> ---` heading (a leading
  `001_` is dropped from the name).

Options go in `collate_script` itself; TextTest adds the page's path after them:
```
[collate_script]
*_page:${TEXTTEST_HOME}/venv/Scripts/html2ascii.exe --ignore spinner,cookie-banner --modals modal-dialog
```

### What the printout doesn't show: know this before approving

html2ascii reads the HTML, and `driver.page_source` is the DOM serialised as markup. Anything that
lives only in the DOM's *properties*, not its attributes, is invisible to it:

- **Text typed into a field is not printed.** `Newsletter/end_page.bee` still shows `Name: === ===`
  after "Charles Darwin" was typed. html2ascii never prints an input's value, only its placeholder:
  not even a `value` attribute the server wrote into the HTML, as when a form comes back with
  validation errors and the user's entries filled in (PetClinic's owner form).
- **Ticked checkboxes and radio buttons print as unticked** (`[ ] Daisy` in `ScoreGarden` although
  Daisy was clicked), and a **dropdown prints all its options, not the one chosen**.
- **Disabled buttons look like enabled ones.**
- **Some ordinary markup makes it stop part-way, and still exit 0**: an `<input type="submit">` or
  `type="button"` with no `value`, or an `<img>` or `<iframe>` with no `src`. It writes "Failed to
  parse browser text" and a traceback to stderr and prints only what it had got to. That stderr
  isn't compared (texttest-commandline, "Checking files the program writes"), so **a truncated
  printout can be approved, and pass, without anyone seeing an error**. When a printout ends
  suspiciously early, look in the kept sandbox's `framework_tmp/<stem>.collate_errs`; then fix the
  page (give the button a `value`, the image a `src`) or `--ignore` the element's class.

So the printout shows what the page *says* (headings, messages, results, which elements exist), not
the state of the form. Check the state through what the application does with it (the score names the
balcony garden), or have a step definition print the values that matter to stdout, which is
compared too:
```python
def print_form_state():
    for field_id in ("newsletter_name", "newsletter_email"):
        print(field_id, "=", driver.find_element(By.ID, field_id).get_attribute("value"))
```

### Hidden elements

html2ascii leaves an element out as hidden only when the HTML says so:
- inline `style="display:none"` (Vue's `v-show`, jQuery's `.hide()`), but not
  `display:none !important` (the value is compared as a whole), and not an inline
  `visibility:hidden` style;
- positioned off-screen with inline `position:absolute` *and* a negative `left`/`top` (`fixed` or
  `relative` with the same offsets is printed);
- a `hidden="..."` or `visibility="hidden"` attribute with a value. A bare `<div hidden>` **is
  printed** (the parser sees no value);
- a `data-test-explicit-display="none"` attribute (below).

Elements hidden by a **stylesheet class** (`.flowerCheckbox { display:none }`, a collapsed
accordion, a closed dropdown menu) are printed as if visible. That's why BeeFriendly's hidden
checkboxes still appear as `[ ]`. Bootstrap's **`d-none`** class is a common case: OSPOS's login
page has migration messages hidden with it, which printed until the collate script got
`--ignore d-none`. Since the page's JavaScript removes the class to show such an element, the
printout still shows it when it's visible. Elements a framework removes from the DOM (Vue's `v-if`, React
conditional rendering) are simply not there, which is the easy case. When stylesheet-hidden content
clutters the printout, either `--ignore` its class, or stamp the browser's computed display into the
HTML before saving it: uitext's `selenium_utils` does that with
`add_explicit_display_tags = "<css selector>"` (it runs `value_of_css_property("display")` on each
matching element and writes `data-test-explicit-display`, which html2ascii obeys). That costs a
browser round trip per element, so keep the selector narrow.

## A server-rendered application: start it from the rig

BeeFriendly's services are started by hand before the run. A single server-rendered application
(Spring MVC with Thymeleaf, Django, Rails, ASP.NET MVC with Razor, PHP) can be started by the rig
itself, one per test, which makes the suite run with one command and the tests independent. The
examples come from two applications, but the points apply to any framework:

- [Spring PetClinic](https://github.com/emilybache/spring-petclinic/tree/main/src/test/texttest)
  (Java): a Spring Boot jar with Thymeleaf pages and an in-memory H2 database. Its
  [`gui_rig.py`](https://github.com/emilybache/spring-petclinic/blob/main/src/test/texttest/gui/gui_rig.py)
  is the full version of the sketch below,
  [`petclinic_server.py`](https://github.com/emilybache/spring-petclinic/blob/main/src/test/texttest/gui/petclinic_server.py)
  starts and stops the jar, and
  [`step_definitions.py`](https://github.com/emilybache/spring-petclinic/blob/main/src/test/texttest/gui/step_definitions.py)
  has the steps.
- [OSPOS](https://github.com/emilybache/opensourcepos/tree/texttest_demo/texttest) (PHP,
  CodeIgniter 4): its
  [`test_rig.py`](https://github.com/emilybache/opensourcepos/blob/texttest_demo/texttest/test_rig.py)
  runs `php spark serve` (CodeIgniter's development server, the PHP built-in server underneath)
  for each test, against a private MariaDB database.

### The rig

```python
# gui_rig.py (PetClinic)
def main():
    port = find_free_port()                      # bind to port 0, read the port, close
    process = start_app(port)                    # java -jar build/libs/app.jar --server.port=<port>
    try:                                         # ... and read its log until "Started ..."
        step_definitions.setup(f"http://127.0.0.1:{port}")
        try:
            if os.path.isfile("use_case.py"):
                exec(compile(open("use_case.py").read(), "use_case.py", "exec"), {})
        finally:
            step_definitions.close()             # saves end_page, quits the browser
    finally:
        stop_app(process)
```

### Keep each test's server apart

- **Each test gets its own server and its own data**: a free port and a fresh database loaded with
  the sample data (PetClinic: in-memory H2; OSPOS: a private MariaDB database). Tests that add
  owners or pets then can't see each other, and run in parallel. Starting a Spring Boot jar took
  10-15 seconds, so PetClinic's 8 tests took about a minute in parallel.
- **Give each server its own files, not only its own database and port.** OSPOS keeps a file
  cache in the checkout (`writable/cache/`), and every test's server, and the developer's own,
  used the same one. Two things in it broke the tests:
  - **The login page allows 5 attempts a minute** per IP address and per username, counted in that
    cache. With three tests that log in, runs passed; adding a fourth made runs started soon
    after each other fail at random: the page after logging in was
    `{"success":false,"message":"Too many attempts..."}`, and the next step couldn't find the
    menu. Each test passes alone; only their sum goes over.
  - **The application's settings are cached there too**, read from whichever database wrote them
    first, so a test that changes a setting would change it for the others, and for the developer.

  The rig now points the cache into the sandbox (`cache.file.storePath`), which fixes both and
  keeps the rate limit on, as in production. Look for every folder the server writes to (cache,
  sessions, uploads, logs, compiled templates) and give each test its own, or check it's harmless
  to share. A failure that appears only when the suite grows, or when runs follow each other
  quickly, is the sign.
- **A database version** (texttest-database) fits here: the rig creates a private database before
  starting the application and dumps the rows afterwards, so "add a pet" shows the page *and* the
  new row. PetClinic runs the same suite on H2 and, with `-v mariadb`, on MariaDB. Slow schema
  creation (OSPOS runs 49 migrations, about 20 seconds) is done once and cached: see
  texttest-database, "When the program makes its own schema".

### Start it as users get it

- **Start it from the build, not the build tool**: `java -jar` on the jar the build made before the
  run, not `gradlew bootRun` in each test. Make the project's test command build first
  (texttest-commandline, "One command to build and test").
- **Run the production configuration, not the framework's test mode.** CodeIgniter's `testing`
  environment is made for PHPUnit: `spark` crashed without PHPUnit's bootstrap, sessions weren't
  really kept, so a login didn't last to the next page, and log messages went to an in-memory
  logger. `development` adds a debug toolbar to every page and unminified scripts. `production`
  pages are what users get, with CSRF protection on, which Selenium handles by submitting the
  real form.
- **Find out what wins: the environment or the application's config file.** The rig shouldn't
  edit the developer's `.env`, but plain environment variables didn't reach OSPOS: PHP was set up
  (`variables_order = "GPCS"`) so that CodeIgniter read its `.env` file first, PHP on Windows drops
  variable names containing dots (`database.default.port`), and a connection string (DSN) passed
  the port as a string, which `mysqli` refuses. The rig passes its settings as one JSON variable
  and adds `texttest/php/` to `PHP_INI_SCAN_DIR`, where a `rig.ini` sets `auto_prepend_file` to a
  script that copies them into `$_ENV` before CodeIgniter starts; CodeIgniter's `.env` loader
  doesn't overwrite values already set. Other frameworks have their own order: check that a
  setting the rig gives (the database name) is the one the application used.
- **Pin the language twice**: the application's default (`-Duser.language=en` for Java) and the
  browser's (`--lang=en-US` and the `intl.accept_languages` preference), since the server picks
  the page's language from the browser's `Accept-Language`.

### Wait for it to start, and stop all of it

- **Wait until it's ready, with a time limit**, before opening the browser:
  - PetClinic waits for the application's "Started ..." line in its log, and keeps reading the log
    afterwards into a file in the sandbox (`app.log`), which isn't compared but is where an error
    page's cause is. The same points as for a service in texttest-mock-http, "The test rig".
  - `spark serve` prints nothing useful when it's ready, so OSPOS's rig polls `/login` until it
    gets any HTTP answer, and stops with an error pointing at `server.log` if the server process
    ends first. Wait for the page to answer, not for a log line, when the log doesn't say.
- **Stop the whole process tree.** `spark serve` runs `php -S` as a child process, so stopping
  only the parent can leave the child serving and holding the port. On Windows the rig runs
  `taskkill /T /F /PID <pid>`. On POSIX it only terminates the parent (not tried); starting the
  server in its own process group (`start_new_session=True`) and killing the group would be safer.

### Its pages

- **Elements to find**: server templates often have ids only on form fields (Thymeleaf's
  `th:field` gives each input `id="<field>"`). Add `data-test-id` to the buttons and links the
  steps click, building the id from data for repeated ones (`th:data-test-id="|add-visit ${pet.name}|"`).
- **After a form post, wait for the next page**, not for an element: see "Waiting for the
  application" above.
- **The browser console reports an error page's status**: a page answered with a 500 gives
  `SEVERE: <url> - Failed to load resource: the server responded with a status of 500`. If the
  rig writes the console's warnings and errors to stderr, as PetClinic's does (filtering the
  port out of the URL), a test of the error page gets that line as a result: approve it, as it
  checks the status too.

## uitext's ready-made helpers

The `uitext` package also has `uitext.selenium.selenium_utils`, a library of step-definition helpers
BeeFriendly doesn't use but a new suite can start from:
- `setup(url, browser="chrome"|"firefox"|"edge")`, headless at 1920x1080 unless
  `USECASE_REPLAY_DELAY` is set (but **Firefox probably always shows a window**: the helper sets
  `options.headless = True`, which current Selenium no longer reads; add `-headless` yourself) (`USECASE_SCREEN_SIZE` changes the size, `USECASE_UI_LANGUAGE` the
  browser language); downloads go to `<sandbox>/downloads`, and `wait_for_download()` waits for one.
- `run_usecase()` runs `usecase.py` (no underscore, unlike BeeFriendly's `use_case.py`) and on an
  exception saves `termination.html` (and `termination.png`) before re-raising.
- Finders by `By.TEST_ID` (`data-test-id`), `enter_text`, `select_from_dropdown`,
  `wait_and_click` (retries stale and covered elements), `wait_for_visible`/`wait_for_invisible`,
  `wait_for_case_insensitive_text`, and hover, right-click, and keyboard helpers.
- `capture_all_text(name)` saves `<name>.html` *and* a `.png` screenshot, never overwriting:
  a second capture with the same name becomes `<name>_2nd_page`, `_3rd_`, ... This works by
  replacing `page` in the name, so **a name without `page` in it hangs on its second capture**
  (the renaming loop never finds a free name). Always end names with `_page`. With
  `capture_numbered = True` it prefixes `001_`, `002_`, ... so pages sort in the order taken.
  It can also inline shadow-DOM content (`find_shadow_dom_info`) so web components get printed.
- `close()` fetches **the browser console log** (Chrome and Edge only; Firefox gives none) and
  writes it to stderr: warnings and errors
  (`global_error_level`) go to `browser_console_error_file`, the rest to `browser_console_file`.
  Comparing these catches JavaScript errors the page doesn't show. BeeFriendly asks Chrome to keep
  the log (`goog:loggingPrefs`) but never reads it: a cheap improvement.

## On CI, and in parallel

**Headless Chrome needs no display**, so the rig above runs unchanged on a CI agent with no screen
(Linux included): nothing to install beyond Chrome itself, which Selenium Manager fetches. Only a
visible browser (`USECASE_REPLAY_DELAY` set) needs a display. BeeFriendly has no CI workflow, so this
is from how Chrome and the rig work, not a run there; texttest-ci has the rest of the CI setup.

**The tests run in parallel** by default (texttest-running-tests, "Tests run in parallel"), and
BeeFriendly's config doesn't change that. Headless browsers don't need the screen or keyboard focus, so they don't get in
each other's way, or in the way of the person at the desk. But:
- **They share the services behind the GUI.** Tests that change server-side state (sign someone up,
  delete a record) must not depend on each other's data, or each test must start its own services on
  free ports with private data, as texttest-microservices does.
- **Firefox through uitext's helpers isn't headless** (above), so it opens a window per test.
- **To watch a test**, select just that one (`-t <test>`) when setting `USECASE_REPLAY_DELAY`, or
  every selected test opens its own browser window at once.

## Making a new test

1. Copy a test folder, keep `use_case.py`, delete the results, add the name to `testsuite.<app>`.
2. Write the use case from existing step definitions; add a step definition if a user action is
   missing.
3. Run it (services up). It fails with "new results" for each page. **Read every printout against
   the real page**, in a visible browser (`USECASE_REPLAY_DELAY=1`, see above) or from the saved
   `.html`: the printout is easy to approve without noticing it shows an error message, a
   half-loaded page, or stops early (see "What the printout doesn't show").
4. Approve, then run the whole suite twice (or the test with `-cp 2`). A wait that misses
   something the page adds a moment later (see "Suggestion lists") passes the first time often
   enough to be approved.

When a layout change fails every test at once, read one diff, check it's only the intended change,
and approve them all together (texttest-design: reading a set of failures).

## Troubleshooting

- **No page results at all, and `ERR_CONNECTION_REFUSED` in stderr**: the front end isn't running, or
  not at the URL the rig opens. The rig doesn't start it, and `setup()` runs before the `try`, so
  nothing is saved and the browser isn't closed.
- **The end page still says "Loading..." or an old value, now and then**: a missing or too-short
  wait. Wait for the result, not for time.
- **A line is missing from a printout now and then**: the page adds it after what the step waited
  for (a screen-reader announcement, a toast). Wait for that too.
- **`StaleElementReferenceException` in a step**: the page reloaded under the step, often because
  `clear()` or typing fired a `change` event that submits a form. See "Step definitions".
- **Tests pass alone and fail together, or when runs follow each other quickly**: the servers share
  something besides the database, such as a login rate limit counted in a shared cache folder. See
  "Keep each test's server apart".
- **"Timed out" on stderr, and the end page shows an error message**: the service behind the action
  failed or isn't running (BeeFriendly: "We're sorry, we're not able to ... at the moment"). Look at
  that service, not the GUI. Both messages are captured, so the failure explains itself.
- **"element not interactable" / "element click intercepted"**: the element is hidden, covered or not
  yet rendered. Click what the user clicks (a label, not a hidden input), or wait until it's
  clickable.
- **A printout differs only in a file name, id or number that changes per run or per build**: add a
  `[run_dependent_text]` filter for `*_page`, like BeeFriendly's asset hash.
- **Printouts differ between machines**: often window size (responsive layouts change what's shown:
  fix the size, as uitext does), browser language, or time zone in dates.

## Known gaps

Not yet covered by these skills. Find out what happens before relying on one:
- Starting a separate front end (a Vite or webpack dev server) and several services from the rig,
  so tests like BeeFriendly's run without manual setup, and recording the browser's calls to the
  back end with CaptureMock (uitext has `add_capturemock_cookie` for a proxy that routes by cookie,
  not shown here). A single server-rendered application is covered above.
- Recording use cases by clicking in a browser rather than writing them.
- Firefox and Safari in practice (Chrome and Edge are covered above), and Edge on Linux. (Running
  on CI without a display is covered above, but not tried with BeeFriendly.)
- Canvas, charts and maps, which have no text in the HTML.
