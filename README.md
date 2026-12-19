# OneSI — Daxil olan sənədlərin süni intellektlə yönləndirilməsi

ИИ читает входящий документ университета (PDF, JPG/PNG, DOCX), определяет тип, извлекает поля,
выбирает отдел-исполнитель и ставит статус `Yönləndirildi` или `Yoxlamada` (если уверенность ниже порога).

## Структура
```
ai/          classifier.py, prompts.py, schema.py, files.py, providers/ (claude.py, gemini.py)   — Cəmil
backend/     FastAPI + SQLite                                                                   — Elşən
frontend/    React + Vite + Tailwind                                                            — Zivər
data/        departments.json, docs/, labels.csv, eval.py                                       — Sevinc
uploads/     сохранённые файлы (в .gitignore)
```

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

## Данные
- `data/raw/` — реальные документы БДУ от организаторов (в `.gitignore`, **не коммитить**: персональные данные).
  В каждой папке пара файлов: сам документ + карточка из системы документооборота
  (`qnv.docx` / PDF) с историей «İcra üçün → кому» — источник правильной разметки.
- `data/labels.csv` — `file_name,true_department_code,true_doc_type`.
