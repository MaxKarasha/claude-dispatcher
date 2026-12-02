# Результати спайку (2026-12-02)

Claude Code 2.1.334, Warp (стабільна версія), macOS, MacBook Air M1.

## 1. Вкладка Warp з командою — працює

Документований спосіб — **Tab Config + URI** (варіант 1 з архітектури):

1. Записати `~/.warp/tab_configs/<імʼя>.toml`:
   ```toml
   name = "cdp-…"
   title = "…"

   [[panes]]
   id = "main"
   type = "terminal"
   directory = "/шлях/до/теки"
   commands = ["cdp _run t-…"]
   ```
2. `open "warp://tab_config/<імʼя>"` — нова вкладка в активному вікні, `commands` виконуються одразу.

Перевірено: тека з пробілом і кирилицею (`…/spike dir/нотатки`), команда виконалась у правильній теці приблизно за 3 с. Шлях іде в поле `directory`, а не в команду, тож екранування в shell не потрібне. Файл конфігу після запуску можна видалити.

`warp://action/new_tab?path=…` лише відкриває теку й нічого не запускає (так каже документація Warp), тому хук у `.zshrc` не потрібен.

## 2. Заблокований екран — вкладка теж відкривається

Перевірено на заблокованому Маці (`CGSSessionScreenIsLocked = Yes`): `open "warp://tab_config/…"` відкрив вкладку, і команда виконалась приблизно за 2,5 с. Тому `cdp` завжди пробує вкладку, а фон — лише запасний шлях, якщо вкладка не підтвердила старт за 15 с (наприклад, Warp не запущено).

## 3. Фонова сесія з Remote Control — працює

```
$ claude --bg --remote-control <назва>
Starting background service…
backgrounded · 378e5faa (idle — send a prompt to start)
  claude attach 378e5faa    open in this terminal
  claude stop 378e5faa      stop this session
```

- Короткий id береться з рядка `backgrounded · <id>`. У `claude agents --json` такі сесії мають `"kind": "background"` і поле `"id"` (короткий id).
- Remote Control вмикається: у журналі сесії (`claude logs <id>`) є рядок `/remote-control is active · … https://claude.ai/code/session_…`.
- Назва з `--remote-control <назва>` у `claude agents --json` **не** потрапляє: там `name` = id. Щоб назва була видна, треба додати `-n <назва>`.
- `claude attach <id>` у новій вкладці Warp (через Tab Config) працює.
- `claude stop <id>` зупиняє сесію.
- **Тека має бути довіреною.** У теці, де Claude ще не запускали, `--bg` одразу завершується з `Workspace not trusted. Run claude in … once and accept the trust prompt, then retry.` Цю причину `cdp` має переказувати.
- **Накладні витрати фонового режиму.** Перший `--bg` запускає службу `claude daemon` (~140 МБ) і запасний процес `bg-spare` із `bg-pty-host` (~180 МБ). Після `claude stop` служба ще якийсь час працює, але завершується сама (позначка `transient`): через ~15 хвилин після зупинки останньої фонової сесії її вже не було. Тому фон — лише запасний шлях, а не основний.

## 4. Нова сесія з телефона в сервері диспетчера — ще не перевірено

Потрібна людина з телефоном. `claude remote-control --no-create-session-in-dir` стартує й пише посилання на середовище (`https://claude.ai/code?environment=env_…`). Чи можна в ньому почати нову сесію з телефона й чи може вона завершитись сама — перевіримо в першому реальному запуску.

Сервер потребує терміналу: без TTY (stdin закритий) він одразу завершується. `cdp dispatcher` працює у вкладці Warp, тож це не проблема.

## 5. Заміри

`bench/rc_server.py <pid> --minutes 3 --every 5`, процес разом із нащадками.

| Що | Памʼять | Процесор |
|---|---|---|
| Сервер `claude remote-control --no-create-session-in-dir`, простій | 151 МБ (макс. 152) | 0,16% |
| Фонова сесія `claude --bg`, простій | 319 МБ (макс. 320) | 0,58% |
| Служба фонового режиму (`daemon` + `bg-spare` + `pty-host`) | ≈ 320 МБ | — |
| Для порівняння: звичайна інтерактивна сесія | 340–620 МБ | — |

Отже, диспетчер у простої коштує ≈ 150 МБ — це вдвічі-вчетверо менше за постійну сесію Claude і не росте з часом.
