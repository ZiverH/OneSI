# OneSI — Daxil olan sənədlərin süni intellektlə yönləndirilməsi

ИИ читает входящий документ университета (PDF, JPG/PNG, DOCX), определяет тип, извлекает поля,
выбирает отдел-исполнитель и ставит статус `Yönləndirildi` или `Yoxlamada` (если уверенность ниже порога).

## Структура
```
ai/          classifier.py, prompts.py, schema.py, files.py, providers/ (claude.py, gemini.py)
backend/     FastAPI: main.py, db.py, models.py, serializers.py, routers/
frontend/    React + Vite + Tailwind
data/        departments.json, build_labels.py, eval.py, raw/ (реальные документы, в .gitignore)
uploads/     сохранённые файлы (в .gitignore)
```

## Запуск (два терминала)
```powershell
uvicorn backend.main:app --reload --port 8000      # из корня репозитория; API: http://localhost:8000/docs
```
```powershell
cd frontend; npm install; npm run dev                # http://localhost:5173
```
База: `DATABASE_URL` в `.env`. По умолчанию SQLite (`onesi.db`), для PostgreSQL в Docker —
`postgresql+psycopg://user:pass@localhost:5432/onesi`. Таблицы и отделы из `data/departments.json`
создаются автоматически при старте backend.

## Установка
```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
copy .env.example .env   # затем вписать ANTHROPIC_API_KEY / GEMINI_API_KEY
```
Python 3.10+. Ключи — только в `.env`, никогда не коммитить.

## Проверка ИИ-модуля из консоли
```powershell
python -m ai.classifier "data\docs\пример.pdf" "data\docs\ərizə.docx"
```
Переключение провайдера: `AI_PROVIDER=claude|gemini` в `.env`.

## Использование из backend
```python
from ai.classifier import classify_document, load_departments
result = classify_document(file_path, load_departments())
# result: doc_type, sender, doc_number, doc_date, subject, deadline, amount,
#         department_code, reason_az, summary_az, confidence,
#         status ("Yönləndirildi" | "Yoxlamada"), model_used, latency_ms, raw_ai_json, error
```
`classify_document` никогда не бросает исключение: при ошибке сети/ИИ/файла вернёт
`status="Yoxlamada"`, `confidence=0`, `department_code=None` и текст ошибки в `error`.

## Основной исполнитель и соисполнители

У документа один **основной исполнитель** (`department_id`: отвечает за срок и статус, по нему порог уверенности) и любое число **соисполнителей** (таблица `document_departments`) с ролью `icra üçün` (тоже исполняет) или `məlumat üçün` (для сведения).
Откуда берутся соисполнители:
- **из текста**: фраза поручения вроде «Maliyyə və təminat Departamenti, İnsan resursları şöbəsi bu əmrdən irəli gələn məsələləri həll etsin» (`ai/coexec.py`, названия подразделений — `unit_aliases` в `data/rules.json`). Проверка без ИИ: `python data/coexec_eval.py` — в архиве 30 из 50 приказов с такой фразой, все найдены;
- **от ИИ** — поле `co_departments` в ответе модели (тот же вызов);
- **от оператора** — метки отделов в форме проверки; выбор оператора сохраняется при повторном анализе.
Фильтр по отделу в «Sənədlər» показывает и документы, где отдел соисполнитель.

## Стоимость: две ступени

`CLAUDE_FAST_MODEL=claude-haiku-5-5` — дешёвая модель читает каждый документ; `CLAUDE_MODEL` (Sonnet 5.5) перечитывает только те, что ушли бы на ручную проверку. Пустое значение — одна модель, как раньше.
Ещё дешевле: неизменная часть промпта кэшируется, PDF с текстовым слоем отправляются текстом (`PDF_AS_TEXT=true`).
Каждый разбор записывает токены и стоимость (карточка, дашборд «Sİ xərci / sənəd»). Замер на 30 документах: Haiku 5.5 — 90% точности, 0,11¢ за документ (≈ $1.10 за 1000).
Сравнить модели: `python data/eval.py --model claude-haiku-5-5 --skip 30 --limit 30`.

## Отсев мусора: статус `Rədd edildi`

Поддельные, пустые, повреждённые и не относящиеся к университету файлы не попадают в отделы, очередь проверки и статистику:
- **до ИИ, бесплатно** (`ai/precheck.py`): пустой файл, расширение не совпадает с содержимым (`.pdf` без `%PDF`, `.docx` не Word-архив), PDF/DOCX/картинка не открываются, в документе нет ни текста, ни скана;
- **ИИ**: поле `relevant=false` (рецепт, реклама, бессмыслица) при низкой уверенности → `Rədd edildi`; при высокой уверенности — на ручную проверку;
- **оператор**: кнопка «Lazımsızdır — rədd et» в очереди проверки. Ошибочно отклонённый документ можно вернуть: выбрать отдел в карточке.

## Приём по почте

Система сама читает почтовый ящик дəftərxana (IMAP) и отправляет каждое новое письмо в тот же конвейер, что и загрузку:
- текст письма становится документом (`.txt`: от кого, тема, дата, текст);
- каждое вложение (PDF, JPG/PNG, DOCX, содержимое ZIP/RAR) становится отдельным документом;
- короткое сопроводительное письмо («см. вложение») отдельным документом не считается;
- письмо помечается прочитанным, повтор с тем же `Message-ID` не сохраняется;
- в карточке документа: «Daxil olma forması: E-poçt» и адрес отправителя, в таблице — значок ✉.

Настройка в `.env` (для Gmail: включить двухэтапную проверку и создать пароль приложения):
```
MAIL_ENABLED=true
IMAP_HOST=imap.gmail.com
IMAP_USER=...
IMAP_PASSWORD=...        # пароль приложения, не основной пароль
MAIL_POLL_SECONDS=60
MAIL_AUTO_ANALYZE=true   # false — ИИ запускается только кнопкой «Təhlil et»
```
Ящик проверяется раз в минуту, за один раз берётся не больше `MAIL_MAX_PER_POLL` писем. На экране «Yüklə» есть кнопка «Poçtu indi yoxla» для проверки вручную (удобно на демо).
Каждый документ из письма — это платный вызов ИИ; для демо лучше отдельный пустой ящик.

## Данные
- `data/raw/` — реальные документы БДУ от организаторов (в `.gitignore`, **не коммитить**: персональные данные).
  В каждой папке пара файлов: сам документ + карточка из системы документооборота
  (`qnv.docx` / PDF) с историей «İcra üçün → кому» — источник правильной разметки.
- `data/labels.csv` — `file_name,true_department_code,true_doc_type`.

### Разметка и точность
```powershell
python data/build_labels.py     # -> data/raw/cards.csv, executors.csv, labels.csv
```
Затем в `data/raw/executors.csv` вписать `department_code` для каждого исполнителя/типа и запустить
скрипт ещё раз — `labels.csv` заполнится.
```powershell
python data/eval.py --limit 20            # точность на случайных 20 документах
python data/eval.py --provider gemini     # сравнить провайдера
```
