# شرح مشروع KenKen من الصفر (GUIDE_AR)

الملف ده ملخّص سريع للمشروع وكل ملف فيه. الشرح الكامل سطر بسطر (مع أسئلة المناقشة) موجود في **دليل المذاكرة العربي PDF** في الـ Team Resources.

---

## 1) الفكرة في دقيقة

**KenKen** لعبة زي السودوكو: لوحة N×N، وكل صف وكل عمود لازم فيه الأرقام من 1 لـ N من غير تكرار. اللوحة مقسومة لمناطق اسمها **cages**، وكل cage عليه **هدف + عملية**، مثلاً `11+` يعني مجموع أرقام الـ cage = 11.

المشروع بيحل اللعبة بـ **3 طرق** ويقارن بينهم (ده المطلوب في Project 14):

| الطريقة | الفكرة |
|---|---|
| **Backtracking** | يحط رقم رقم، ولو لقى إن الرقم بيكسر قاعدة يرجع خطوة ويجرب غيره (زي كود N-Queens في السكشن). بيضمن الحل لو موجود. |
| **Genetic Algorithm (GA)** | يبدأ بحلول عشوائية فيها غلط، ويعمل selection و crossover و mutation جيل ورا جيل. |
| **Memetic Algorithm (MA)** | نفس الـ GA بالظبط + **Local Search**: كل حل جديد (باحتمال p_ls) بيتحسّن بنفسه قبل ما يدخل الـ population. |

---

## 2) المشروع جزئين

```
User  <->  React (UI)  <->  Flask API  <->  algorithms (Python)
              frontend/             backend/app.py   backend/*.py
```

- **backend (Python)**: كل الذكاء هنا.
- **frontend (React)**: بيرسم بس، ومفيهوش أي حل.

**لما تدوس Solve:** الـ React يبعت البازل + الخوارزمية + الإعدادات → Flask يتأكد إن كل حاجة سليمة ويشغّل الخوارزمية في thread → اللقطات بتتبعت سطر سطر (NDJSON streaming) فتشوف الحل لايف → في الآخر `verify()` المستقلة بتتأكد إن الحل صح → النتيجة والـ metrics والرسومات بتظهر. **Stop** بيقفل الاتصال فالخوارزمية تقف.

---

## 3) الـ Cost والـ Fitness (أهم نقطة رياضية)

- **Cost** (بنصغّره): عدد الأرقام المكررة في الأعمدة (والصفوف، بس دي دايماً 0 عندنا) + مجموع أخطاء الـ cages. **Cost = 0 يعني حل كامل.**
- **Fitness** (بنكبّره) = `1 / (1 + Cost)` — نفس معادلة السكشن بالظبط. Fitness = 1 يعني حل.
- الاتنين بيرتّبوا الحلول نفس الترتيب، فالـ tournament والـ elitism والـ local search شغالين على الـ cost مباشرة، والـ **roulette wheel** بس هو اللي محتاج الـ fitness (لأنه محتاج قيمة موجبة بتكبر مع الجودة).
- خطأ الـ cage: `0` لو صح، `2` لو قسمة مش مظبوطة، وإلا `1 + min(1, |القيمة − الهدف| / الهدف)`.

---

## 4) الباك إند ملف ملف

| الملف | المسؤول | فيه إيه |
|---|---|---|
| `kenken_core.py` | Miram | `Cage` (evaluate, error, partial_ok)، `KenKenPuzzle` (validate, cost, verify, violated_cells, to_dict/from_dict)، `fitness_from_cost`، `SolveResult`، ومولّد البازلز `generate_puzzle` |
| `backtracking.py` | Fatma | `BacktrackingSolver`: `candidates` (الأرقام المسموحة)، `pick_cell` (MRV اختياري)، `search` (الـ recursion والـ undo)، `solve`، `count_solutions`، `analyze` (none / unique / multiple / unknown) |
| `presets.py` | Fatma | البازل الرسمي 6×6 من الـ PDF وحله، وبازلز متولّدة بـ seed ثابت |
| `genetic.py` | Zeyad | `GeneticSolver`: initial population، tournament / roulette، uniform / one-point crossover، guided / random swap mutation، generational+elitism / (μ+λ)، random immigrants، شروط التوقف |
| `memetic.py` | Abdelrahman | `MemeticSolver` = الـ GA + `local_search` (hill climbing على swaps جوه الصف) باحتمال `ls_rate` |
| `app.py` | Zeyad | الـ API: `/api/presets`، `/api/generate`، `/api/analyze`، `/api/solve`، `/api/compare` + الـ validation والـ streaming والـ Stop |
| `benchmark.py` | Abdelrahman | مقارنة سريعة للتلاتة من الـ terminal |
| `tests/` | الكل | 229 test بالـ pytest |

**ملحوظة عن الـ Local Search:** في كل pass بنخلط كل الـ swaps الممكنة (جوه نفس الصف) ونجربهم واحد واحد؛ أي swap يقلّل الـ cost بنسيبه ونكمّل على الباقي، وأي swap مش بيحسّن بنرجّعه. بنقف لو pass كامل محصلش فيه تحسين أو خلصنا `ls_passes`. بنسميها *randomized sequential-improvement hill climbing* (اسم وصفي، مش اسم من الكتب).

---

## 5) الفرونت إند (Khaled)

| الملف | وظيفته |
|---|---|
| `App.jsx` | الـ state كلها، والإعدادات الافتراضية، وتشغيل Solve / Compare / Stop |
| `backendApi.js` | كل طلبات الـ HTTP، وقراية الـ stream سطر سطر، وتحويل إعدادات الواجهة لـ JSON، والتحقق من القيم |
| `components/PuzzleBoard.jsx` | رسم اللوحة SVG، وتحديد الخلايا بالسحب، والخلايا الغلط بالأحمر |
| `components/CageEditor.jsx` | إضافة cage (العملية + الهدف)، تراجع، مسح |
| `components/PuzzleSourcePanel.jsx` | الحجم، preset، random، empty grid، حفظ وفتح JSON |
| `components/SolverPanel.jsx` | تابات الخوارزميات والإعدادات (Advanced settings) وأزرار Solve / Stop / Compare |
| `components/ResultCard.jsx` | النتيجة: Verified correct أو Not solved، وسبب التوقف، والـ metrics |
| `components/ComparisonTable.jsx` | مقارنة التلاتة (الوقت والمجهود) |
| `components/ConvergenceChart.jsx` | رسمة GA لوحدها، ورسمة MA لوحدها، ورسمة GA ضد MA (best و average cost لكل generation) |

---

## 6) التجارب (Norhan)

- `experiments/run_experiments.py`: كل تجربة بتغيّر إعداد واحد بس من الـ baseline (100 × 300)، على 4 بازلز × 15 seed. التجارب: A selection، B crossover، C mutation، D population size، E local search (p_ls = 0 / 0.2 / 0.6 / 1)، F survivor selection، G elitism، H mutation rate، I crossover rate، J مقارنة التلاتة، J2 GA ضد MA بنفس الإعدادات، J3 بنفس الوقت، K حجم البازل.
- `experiments/make_plots.py`: بيعمل `results/experiment_summary.csv` (نسبة النجاح، المتوسط، الوسيط…) والرسومات في `results/plots/`.
- **النجاح = الحل عدّى على `verify()`**. الـ runs اللي فشلت متسجلة ومش متشالة.

---

## 7) التشغيل (Windows PowerShell)

```powershell
# Terminal 1
cd backend
py -m venv .venv
.\.venv\Scripts\Activate.ps1
py -m pip install -r requirements.txt
py app.py

# Terminal 2
cd frontend
npm ci
npm run dev          # open http://localhost:5173

# tests
cd backend
py -m pytest -q
```
