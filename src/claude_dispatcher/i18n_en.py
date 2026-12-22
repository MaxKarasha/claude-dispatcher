"""Англійські переклади: ключ — український рядок із коду, значення — англійський (ті самі `{поля}`)."""

PLURALS: dict[tuple[str, str, str], tuple[str, str]] = {
    ("проєкт", "проєкти", "проєктів"): ("project", "projects"),
    ("жива сесія", "живі сесії", "живих сесій"): ("live session", "live sessions"),
    ("запуск", "запуски", "запусків"): ("launch", "launches"),
    ("процес", "процеси", "процесів"): ("process", "processes"),
    ("дочірній", "дочірні", "дочірніх"): ("child process", "child processes"),
}

EN: dict[str, str] = {
    # ---- каталог, конфіг, реєстр ----
    "Каталог проєктів cdp. Редагуй вільно: назва, шлях, pinned, archived,\n"
    "permission_mode, note. Нові теки з історії Claude дописуються в кінець.":
        "cdp project catalog. Edit freely: name, path, pinned, archived,\n"
        "permission_mode, note. New folders from Claude history are appended at the end.",
    "{file}: «project» має бути масивом таблиць [[project]]. Виправ файл (cdp edit).":
        "{file}: “project” must be an array of tables [[project]]. Fix the file (cdp edit).",
    "Проєкт уже є в каталозі: {path}": "Project is already in the catalog: {path}",
    "Невідомі поля: {fields}": "Unknown fields: {fields}",
    "{file}: {error}. Виправ файл (cdp edit) і спробуй ще раз.": "{file}: {error}. Fix the file (cdp edit) and try again.",
    "{file}: {error}. Виправ файл і спробуй ще раз.": "{file}: {error}. Fix the file and try again.",
    "Кілька проєктів підходять під «{query}»": "Several projects match “{query}”",
    "Проєкт «{query}» не знайдено": "Project “{query}” not found",

    # ---- час і памʼять ----
    "ще не запускався": "never launched",
    "{m} хв тому": "{m} min ago",
    "{h} год тому": "{h} h ago",
    "учора": "yesterday",
    "{d} дн. тому": "{d} days ago",
    "{s} с": "{s}s",
    "{m} хв": "{m} min",
    "{h} год {m} хв": "{h} h {m} min",
    "{h} год": "{h} h",
    "{d} дн {h} год": "{d} d {h} h",
    "{d} дн": "{d} d",
    "{mb:>5.0f} МБ": "{mb:>5.0f} MB",
    "{mb:.0f} МБ": "{mb:.0f} MB",

    # ---- командний рядок ----
    "Додано: {name}  {path}": "Added: {name}  {path}",
    "Додано: {name}": "Added: {name}",
    "Проєктів: {projects} · сесій: {sessions} (у фоні {background}) · диспетчер: {dispatcher}":
        "Projects: {projects} · sessions: {sessions} ({background} in background) · dispatcher: {dispatcher}",
    "працює": "running",
    "не запущено": "not running",
    "процесів без сесії: {n} (cdp procs)": "processes without a session: {n} (cdp procs)",
    "{name}: відкрито вкладку Warp": "{name}: opened a Warp tab",
    "{name}: запущено у фоні ({id}). Відкрити у вкладці: cdp sessions":
        "{name}: started in the background ({id}). Open in a tab: cdp sessions",
    "{name}: не вдалося — {error}": "{name}: failed — {error}",
    "Сьогодні запусків не було.": "No launches today.",
    "Живих сесій Claude немає.": "No live Claude sessions.",
    "фон": "background",
    "вкладка": "tab",
    "з телефона": "from phone",
    "{name}: відкрито у вкладці Warp": "{name}: opened in a Warp tab",
    "{name}: сесію закрито, розмова збережена": "{name}: session closed, conversation saved",
    "Зупинено «{label}» (PID {pid})": "Stopped “{label}” (PID {pid})",
    "і {children}": "and {children}",
    "«{name}»": "“{name}”",
    "Жодна сесія Claude зараз нічого не тримає запущеним.": "No Claude session is keeping anything running right now.",
    "Архів порожній.": "The archive is empty.",
    "Проєктів немає. Запусти claude у потрібній теці або додай: cdp add <шлях>":
        "No projects yet. Run claude in the folder you need or add one: cdp add <path>",
    "ще не створено": "not created yet",

    # ---- --help ----
    "Диспетчер сесій Claude Code для macOS і Warp.": "Claude Code session dispatcher for macOS and Warp.",
    "команда": "command",
    "список проєктів": "list projects",
    "лише архівні": "archived only",
    "додати проєкт у каталог (зокрема «на майбутнє»)": "add a project to the catalog (even one for later)",
    "перейменувати проєкт": "rename a project",
    "сховати проєкт в архів": "move a project to the archive",
    "повернути проєкт з архіву": "restore a project from the archive",
    "відкрити projects.toml у редакторі": "open projects.toml in your editor",
    "картки проєктів (те саме, що екран «Проєкти»)": "project cards (same as the Projects screen)",
    "коротко: скільки проєктів і сесій, останні проєкти": "at a glance: projects, sessions, recent projects",
    "запустити проєкт без опитувальника": "start a project without the survey",
    "назва, частина назви або шлях": "name, part of a name, or path",
    "у цьому вікні": "in this window",
    "у новій вкладці Warp": "in a new Warp tab",
    "з Remote Control": "with Remote Control",
    "без Remote Control": "without Remote Control",
    "продовжити останню сесію": "continue the last session",
    "квитки запуску за сьогодні": "today's launch tickets",
    "живі сесії Claude": "live Claude sessions",
    "простий текст без TUI": "plain text, no TUI",
    "відкрити фонову сесію у вкладці Warp": "open a background session in a Warp tab",
    "id або назва сесії": "session id or name",
    "закрити сесію (фонову чи у вкладці); розмова зберігається": "close a session (background or tab); the conversation is kept",
    "процеси від сесій Claude: сервери, скрипти": "processes started by Claude sessions: servers, scripts",
    "`cdp procs` лише показує процеси. Зупинити: cdp kill {target}": "`cdp procs` only lists processes. To stop one: cdp kill {target}",
    "PID|порт|назва": "PID|port|name",
    "зупинити процес разом із дочірніми": "stop a process along with its children",
    "запустити диспетчер (сервер Remote Control)": "start the dispatcher (Remote Control server)",
    "перезаписати CLAUDE.md і settings.json хабу шаблонами": "overwrite the hub's CLAUDE.md and settings.json with the templates",
    "без постійної сесії: ≈150 МБ, сесію відкриваєш сам": "no persistent session: ≈150 MB, you open a session yourself",
    "без меню: вкладка повністю віддається серверу": "no menu: the tab is given over to the server entirely",

    # ---- диспетчер ----
    "\nЗ телефона: застосунок Claude → «Код» → сесія «Диспетчер…» (вона завжди в списку).\n"
    "  Напиши будь-що (або просто відкрий, якщо кнопки вже чекають) → тисни проєкт → «Нова» чи «Продовжити».\n"
    "  Можна й текстом: «shop-api», «3 продовж», «що працює», «відкрий shop-api», «закрий shop-api», «процеси», «запуски».\n"
    "  Закінчив у проєкті — напиши там /exit: Claude завершиться, вкладка на Маці закриється.\n":
        "\nFrom your phone: Claude app → “Code” → session “Dispatcher…” (it's always in the list).\n"
        "  Type anything (or just open it if the buttons are already waiting) → tap a project → “New” or “Continue”.\n"
        "  Text works too: “shop-api”, “3 continue”, “what's running”, “open shop-api”, “close shop-api”, “processes”, “launches”.\n"
        "  Done with a project? Type /exit there: Claude quits and the tab on the Mac closes.\n",
    "Проєкт зник із каталогу": "The project is gone from the catalog",
    "проєкт зник із каталогу": "the project is gone from the catalog",
    "{name}: відкрито нову вкладку Warp": "{name}: opened a new Warp tab",
    "{name}: вкладка не відкрилась, запущено у фоні ({id})": "{name}: the tab didn't open, started in the background ({id})",
    "команду claude не знайдено в PATH — встанови Claude Code або додай його в PATH.":
        "claude command not found in PATH — install Claude Code or add it to PATH.",
    "Зупинити диспетчер? Телефон більше не зможе запускати проєкти. [y/n] ":
        "Stop the dispatcher? Your phone won't be able to launch projects anymore. [y/n] ",
    "Диспетчер зупинено.": "Dispatcher stopped.",
    "Диспетчер": "Dispatcher",
    "лише сервер (--light)": "server only (--light)",
    "сервер + постійна сесія-диспетчер": "server + persistent dispatcher session",
    "працює · {mode} · ≈{mb:.0f} МБ": "running · {mode} · ≈{mb:.0f} MB",
    "сервер зупинився": "the server stopped",
    "натисни q і запусти cdp dispatcher знову": "press q and run cdp dispatcher again",
    "посилання для телефона: {url}": "link for your phone: {url}",
    "меню cdp (відкривається й закривається, памʼять не тримає)": "cdp menu (opens and closes, holds no memory)",
    "зупинити диспетчер": "stop the dispatcher",
    "Тека диспетчера: {hub}": "Dispatcher folder: {hub}",
    "Remote Control: сервер «{name}» без сесії в простої (≈150 МБ). На телефоні: Devices → New session":
        "Remote Control: server “{name}” with no idle session (≈150 MB). On your phone: Devices → New session",
    "Remote Control: сервер «{name}» з однією постійною сесією-диспетчером (≈450 МБ)":
        "Remote Control: server “{name}” with one persistent dispatcher session (≈450 MB)",
    "Мак не має засинати, поки тебе немає. Кришка закрита = сон.":
        "The Mac must not sleep while you're away. Lid closed = sleep.",
    "далі працює claude remote-control · Ctrl+C — зупинити": "claude remote-control runs from here · Ctrl+C to stop",

    # ---- запуск ----
    "Тека ще не довірена для Claude. Запусти `claude` у ній один раз за Маком і прийми запит на довіру.":
        "The folder isn't trusted by Claude yet. Run `claude` in it once at the Mac and accept the trust prompt.",
    "Команду claude не знайдено в PATH — встанови Claude Code або додай його в PATH.":
        "claude command not found in PATH — install Claude Code or add it to PATH.",
    "claude --bg завершився з помилкою": "claude --bg exited with an error",
    "claude --bg не відповів вчасно": "claude --bg didn't respond in time",
    "Теки немає: {path}": "Folder doesn't exist: {path}",
    "теки немає: {path}": "folder doesn't exist: {path}",
    "Не вдалося запустити claude: {error}": "Couldn't start claude: {error}",
    "не вдалося запустити claude: {error}": "couldn't start claude: {error}",
    "квиток запуску не знайдено — можливо, його вже прибрано.": "launch ticket not found — it may have been cleaned up already.",
    "цей запуск уже оброблено (можливо, сесію запущено у фоні).": "this launch was already handled (the session may have started in the background).",
    "Сесія не підтвердила старт за {timeout:g} с": "The session didn't confirm startup within {timeout:g} s",
    "Тимчасовий конфіг cdp, видаляється автоматично.": "Temporary cdp config, deleted automatically.",

    # ---- сесії ----
    "Команду claude не знайдено в PATH — без неї список сесій недоступний.":
        "claude command not found in PATH — the session list is unavailable without it.",
    "claude agents --json не відповів за 15 с.": "claude agents --json didn't respond within 15 s.",
    "claude agents --json завершився з помилкою: {error}": "claude agents --json failed: {error}",
    "claude agents --json повернув не JSON — можливо, змінився формат.":
        "claude agents --json returned something other than JSON — the format may have changed.",
    "claude agents --json повернув неочікуваний формат.": "claude agents --json returned an unexpected format.",
    "це сесія-диспетчер — її зупиняє `q` у вкладці диспетчера": "it's the dispatcher session — stop it with `q` in the dispatcher tab",
    "це поточна сесія, з якої викликано cdp": "it's the current session that cdp was called from",
    "Відкрити у вкладці можна лише фонову сесію.": "Only a background session can be opened in a tab.",
    "«{name}» не закриваю: {reason}.": "Not closing “{name}”: {reason}.",
    "«{name}» уже завершилась.": "“{name}” has already ended.",
    "Сесію не знайдено": "Session not found",
    "Кілька сесій підходять: ": "Several sessions match: ",

    # ---- процеси ----
    "ще {n}": "{n} more",
    "shell · чекає на {target}": "shell · waiting for {target}",
    "shell · цикл": "shell · loop",
    "Процес не знайдено": "Process not found",
    "Кілька процесів підходять: ": "Several processes match: ",
    "«{label}» уже завершився.": "“{label}” has already exited.",
    "це процес, з якого запущено cdp": "it's the process cdp was started from",
    "сесія активна": "session active",
    "сесія активна, процес відʼєднався": "session active, process detached",
    "сесію закрито": "session closed",
    "сесія невідома": "session unknown",

    # ---- TUI: загальне ----
    "вибір": "select",
    "назад": "back",
    "вийти": "quit",
    "відкрити": "open",
    "оновити": "refresh",
    "закрити": "close",
    "зупинити": "stop",
    "Натисни Enter…": "Press Enter…",
    "відкриваю вкладку Warp для «{name}»": "opening a Warp tab for “{name}”",
    "{name}: вкладку відкрито": "{name}: tab opened",
    "{name}: вкладка не відкрилась, сесію запущено у фоні ({id}). Відкрити: cdp sessions":
        "{name}: the tab didn't open, the session started in the background ({id}). Open: cdp sessions",

    # ---- TUI: головне меню ----
    "Диспетчер сесій Claude Code": "Claude Code session dispatcher",
    "рахую…": "counting…",
    "Проєкти": "Projects",
    "картки, пошук, запуск тут або в новій вкладці Warp": "cards, search, launch here or in a new Warp tab",
    "Живі сесії": "Live sessions",
    "що зараз працює; фонову — у вкладку, будь-яку — закрити": "what's running now; open in a tab, close any",
    "Диспетчер для телефона": "Phone dispatcher",
    "одна постійна сесія з кнопками, ≈450 МБ": "one persistent session with buttons, ≈450 MB",
    "Новий проєкт": "New project",
    "додати теку в каталог, зокрема «на майбутнє»": "add a folder to the catalog, even one for later",
    "cdp add <шлях>": "cdp add <path>",
    "Архів": "Archive",
    "сховані проєкти; Enter — повернути": "hidden projects; Enter to restore",
    "Редагувати каталог": "Edit catalog",
    "projects.toml у редакторі: назви, архів, режими": "projects.toml in your editor: names, archive, modes",
    "Запуски сьогодні": "Today's launches",
    "що запускалось, звідки й чи вдалося": "what was launched, from where, and whether it worked",
    "Процеси": "Processes",
    "сервери й скрипти від сесій; зупинити забуте": "servers and scripts from sessions; stop leftovers",
    "Зупинити диспетчер": "Stop dispatcher",
    "закрити меню й зупинити сервер у цій вкладці": "close the menu and stop the server in this tab",
    "Порада: `cdp <частина назви>` — одразу до проєкту, `cdp --help` — усі команди.":
        "Tip: `cdp <part of a name>` jumps straight to a project, `cdp --help` lists all commands.",
    "одразу": "jump",
    "{n} у фоні": "{n} in background",
    "сесії недоступні": "sessions unavailable",
    "без сесії → 8": "without a session → 8",
    "диспетчер працює у цій вкладці": "dispatcher running in this tab",
    "диспетчер працює": "dispatcher running",
    "диспетчер не запущено": "dispatcher not running",
    "Новий проєкт: шлях до теки (можна такої, якої ще немає)": "New project: folder path (it may not exist yet)",

    # ---- TUI: архів і запуски ----
    "Архів проєктів": "Project archive",
    "повернути з архіву": "restore from archive",
    "Проєкт": "Project",
    "Шлях": "Path",
    "Архів порожній. Сховати проєкт: клавіша a на картці.": "The archive is empty. To hide a project, press a on its card.",
    "Архівні проєкти не показуються в картках, але памʼятаються.": "Archived projects are hidden from the cards but remembered.",
    "«{name}» повернуто з архіву": "“{name}” restored from the archive",
    "✔ запущено": "✔ started",
    "◐ у фоні": "◐ in background",
    "✔ у вкладці": "✔ in a tab",
    "✖ не вдалося": "✖ failed",
    "… запускається": "… starting",
    "Час": "Time",
    "Де": "Where",
    "Звідки": "From",
    "Стан": "State",
    "Причина": "Reason",
    "телефон": "phone",
    "термінал": "terminal",
    "Сьогодні запусків через cdp не було.": "No launches through cdp today.",
    "{n} за добу.": "{n} in the last 24 hours.",

    # ---- TUI: проєкти ----
    "Проєкти Claude": "Claude projects",
    "пошук: назва, шлях, репозиторій…": "search: name, path, repository…",
    "старт": "start",
    "пошук": "search",
    "сесії": "sessions",
    "закріпити": "pin",
    "назва": "rename",
    "архів": "archive",
    "новий": "new",
    "без git": "no git",
    "Нічого не знайдено.": "Nothing found.",
    "Проєктів ще немає.\nЗапусти claude у потрібній теці або додай проєкт: cdp add <шлях> (або n тут).\n"
    "Каталог — ~/.config/cdp/projects.toml, поведінка — ~/.config/cdp/config.toml.":
        "No projects yet.\nRun claude in the folder you need or add a project: cdp add <path> (or n here).\n"
        "Catalog: ~/.config/cdp/projects.toml, behaviour: ~/.config/cdp/config.toml.",
    "Нова назва для «{name}»": "New name for “{name}”",
    "Сховати «{name}» в архів?\nПовернути: cdp unarchive \"{name}\"": "Move “{name}” to the archive?\nRestore: cdp unarchive \"{name}\"",
    "Теки ще немає:\n{path}\nСтворити її?": "The folder doesn't exist yet:\n{path}\nCreate it?",

    # ---- TUI: опитувальник і діалоги ----
    "Сесія:": "Session:",
    "Телефон:": "Phone:",
    "Де:": "Where:",
    "нова": "new",
    "продовжити останню": "continue last",
    "лише локально": "local only",
    "тут": "here",
    "нова вкладка Warp": "new Warp tab",
    "Питань немає — Enter, щоб стартувати.": "No questions — press Enter to start.",
    "↑↓ питання · ←→ відповідь · Enter старт · Esc назад": "↑↓ question · ←→ answer · Enter start · Esc back",
    "Enter — зберегти · Esc — скасувати": "Enter to save · Esc to cancel",
    "y — так · n / Esc — ні": "y — yes · n / Esc — no",

    # ---- TUI: сесії ----
    "Сесії Claude": "Claude sessions",
    "Гілка": "Branch",
    "Статус": "Status",
    "Старт": "Started",
    "Памʼять": "Memory",
    "відкрити у вкладці": "open in tab",
    "проєкти": "projects",
    "{n} живі · {bg} у фоні · {gb:.1f} ГБ": "{n} live · {bg} in background · {gb:.1f} GB",
    "Немає живих сесій Claude.": "No live Claude sessions.",
    "Enter — фонову відкрити у вкладці Warp. x — закрити сесію (розмова збережеться).":
        "Enter opens a background session in a Warp tab. x closes a session (the conversation is kept).",
    "«{name}» уже у вкладці чи вікні — лише перегляд.": "“{name}” is already in a tab or window — view only.",
    "Не вдалося відкрити вкладку: {error}": "Couldn't open a tab: {error}",
    "«{name}» відкрито у новій вкладці Warp.": "“{name}” opened in a new Warp tab.",
    "Не вдалося закрити: {error}": "Couldn't close: {error}",
    "«{name}» закрито, розмова збережена.": "“{name}” closed, conversation saved.",
    "фонову сесію": "background session",
    "сесію у вкладці": "tab session",
    "Закрити {where} «{name}»?\nРозмова збережеться — потім «Продовжити останню».":
        "Close {where} “{name}”?\nThe conversation is kept — pick “Continue last” later.",

    # ---- TUI: процеси ----
    "Процеси від сесій Claude": "Processes from Claude sessions",
    "Що": "What",
    "Команда": "Command",
    "Сесія": "Session",
    "Порти": "Ports",
    "Живе": "Age",
    "відкрити порт": "open port",
    "● активна": "● active",
    "◐ активна": "◐ active",
    "○ закрита": "○ closed",
    "○ невідома": "○ unknown",
    "{n} без живої сесії": "{n} without a live session",
    "Не вдалося прочитати процеси: {error}": "Couldn't read processes: {error}",
    "старт {started}": "started {started}",
    "тека невідома": "folder unknown",
    "дерево: {tree}": "tree: {tree}",
    "Не вдалося зупинити: {error}": "Couldn't stop: {error}",
    "Зупинено «{label}»": "Stopped “{label}”",
    "Сесія ще активна — якщо Claude чекає на цей процес, він побачить, що той завершився.":
        "The session is still active — if Claude is waiting on this process, it will see that it exited.",
    "Сесії вже немає — процес просто висить.": "The session is gone — the process is just hanging around.",
    "Зупинити «{label}» (PID {pid})?": "Stop “{label}” (PID {pid})?",
    "Цей процес не слухає жодного порту.": "This process isn't listening on any port.",
    "Не вдалося відкрити {url}: {error}": "Couldn't open {url}: {error}",
    "Відкрито {url} у браузері.": "Opened {url} in the browser.",
}
