# Что мы добавили к 42shell

За нулевой этап принята загрузка [HAKATON b1d52ec](https://github.com/AlexKulov/42shell/tree/b1d52ecebeda16e267ea94ca05c62e864687e11c) с подмодулями. В репозитории сохранены нужные исходники и ресурсы, без части примеров и необязательных графических модулей. Ниже перечислены дополнения учебных веток. Исходники преподавателя в 42change, 42dev, 42support, 42core/Source, 42core/Include и 42core/Kit для поиска не правились.

## 1. Код, который мы написали

| Файл | Роль |
|---|---|
| [Student/auto.py](Student/auto.py) | Новый планировщик. Ищет порядок городов, тестирует пары и интервалы, выбирает нормали панелей, пишет команды, запускает симулятор и считает повторы. |
| [Student/generate.py](Student/generate.py) | Прежний генератор урока и варианта Team с заданным вручную порядком. В новой задаче из Team/plan.csv берётся только распределение объектов по четырём аппаратам. |
| [Student/check.py](Student/check.py) | Проверка урока и исходных 40 городов. Для повторов используется evaluate в auto.py. |
| [Student/diagnostic/observe.c](Student/diagnostic/observe.c) | Наш отдельный наблюдатель. Считывает заряд, тень, угол от надира и высоту цели над горизонтом. В этой ветке пишет также sun.csv и сохраняет углы каждые 0,1 с. Не командует маховиками. |
| [Student/diagnostic/CMakeLists.txt](Student/diagnostic/CMakeLists.txt) | Сборка дополнительного наблюдателя и штатной графики под Windows x64. |
| [Student/run.cmd](Student/run.cmd) | Подготовка рабочих папок урока и Team, запуск и сверка контрольных сумм. |
| 1-Lesson.cmd, 2-Lesson-3D.cmd, 3-Team.cmd, 4-Team-3D.cmd | Ярлыки запуска базовых сценариев из student-solution. |
| [5-Auto.cmd](5-Auto.cmd) | Распаковка лучшего сценария и запуск оригинального симулятора без Python. |

В 42core/42sh.exe используется штатный POINT_FSW. Файл 42core/42audit.exe собирается с нашим наблюдателем отдельно. Файл 42core/42view.exe — графическая сборка, freeglut.dll — библиотека. Это готовые программы и зависимости.

## 2. Входные файлы, которые мы настроили

Общая основа хранится в [Student/template](Student/template). Папки Student/Lesson и Student/Team созданы генератором. Для повторов используйте содержимое [Auto.zip](outputs/student-auto/Auto.zip). Внутри следующие файлы.

| Файлы | Откуда взялись и что задают |
|---|---|
| Inp_Sim.txt | Настройки 42shell, дата и шаг моделирования, четыре аппарата, 40 городов по заданию. |
| Inp_Cmd.txt | Генерируется Python. Временная последовательность команд POINT_FSW и Point. |
| plan.csv | Генерируется Python. Колонки sc, goal, start_s, stop_s. Человекочитаемые интервалы задач. Все промежуточные команды находятся в Inp_Cmd.txt. |
| Orb_5.txt, Orb_4.txt, Orb_3.txt, Orb_H9.txt | Шаблоны орбит с выбором записи TLE. |
| TLE_ELEKTRO.txt | Набор орбитальных данных четырёх реальных аппаратов, а не написанный нами алгоритм. |
| SC_Simple1.txt, SC_Simple2.txt, SC_Simple3.txt, SC_Simple4.txt | Модель аппарата из задания и её копии с разными именами. |
| SPS_Simple1.txt, SPS_Simple2.txt, SPS_Simple3.txt, SPS_Simple4.txt | Шаблон питания преподавателя. Подобраны нормали панелей и метки, после OFF добавлено число 0 по формату загрузчика. |
| Inp_Graphics.txt, Inp_FOV.txt, Report+.txt | Настройки штатных окон, камер и отчётов. |
| Inp_IPC.txt, Inp_Region.txt, Inp_TDRS.txt | Служебные файлы из комплекта 42shell. |

## 3. Что получается автоматически

- **outputs/student-auto/** — переносимый архив Auto.zip, параметры поиска design.json, таблица сравнения comparison.csv, список сеансов visits.csv, расписание plan.csv, результаты score.json и калибровочные направления Солнца sun.csv.
- **42core/Run…/** — локальные рабочие каталоги. В них 42shell создаёт bodyAxisL_SC*.42, pVecL_SC*.42, latlng_SC*.42, CsgFlightData.json и другие отчёты. audit.csv и sun.csv создаёт только дополнительная программа 42audit.exe.
- Student/Lesson.sha256 и Student/Team.sha256 — контрольные суммы прежних прогонов. outputs/student-solution/Student.xlsx, Lesson.csv, Team.csv и Student-inputs.zip относятся к предыдущей задаче на 40 городов без повторов.
- README.md, FILES.md, .gitignore и .gitattributes — описание и настройки репозитория.

Для передачи преподавателю достаточно папки Auto из Auto.zip. Для воспроизведения подбора нужны также Student/auto.py, Student/Team, калибровочная таблица и обе консольные сборки.

