# UI sweep (card 7.31)

- ✅ **every page at 1440 wide**: clean
- ✅ **every page at 1280 wide**: clean
- ✅ **every page at 1024 wide**: clean
- ✅ **every page at 768 wide**: clean
- ✅ **390 wide: the menu**: menu button True, sidebar folded True, navigates and closes True
- ✅ **every page at 390 wide**: clean
- ✅ **loading (2.5 s network delay, moving between pages)**: {'playbook': True, 'discover': True, 'contacts': True, 'calls': True, 'settings': True, 'today': True}
- ✅ **features down (API blocked, sign-in up): every page**: {'today': 'clear message', 'playbook': 'clear message', 'discover': 'clear message', 'contacts': 'clear message', 'calls': 'clear message', 'settings': 'clear message'}
- ✅ **the whole server down**: server-down screen True, sent to sign-in False, recovered True
- ✅ **Tab through the Playbook page**: ['nav-today', 'nav-playbook', 'nav-discover', 'nav-contacts', 'nav-calls', 'nav-settings', 'lang-en', 'lang-zh', 'sign-out', 'export-obsidian', 'open-seed', 'open-brief', 'open-add', 'filter-you']; without a visible ring: none
- ✅ **a dialog by keyboard (Brief me)**: opened True, focus stayed inside True, closed True, focus back on open-brief
- ✅ **every button, link and field has a name**: all named
- ✅ **badge contrast (WCAG AA 4.5:1 for small text)**: all pass
- ✅ **console while signed in (every page, every width, keyboard, labels)**: none

(API-blocked runs logged 0 expected network errors; not counted.)
