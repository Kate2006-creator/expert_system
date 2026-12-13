(deftemplate answer (slot question (type SYMBOL)) (slot value (type STRING)) (slot cf (type FLOAT) (allowed-values 1.0) (default 1.0)))

(deftemplate run-mode (slot value (default console)))

(deftemplate phase (slot value))
(deftemplate diagnostic (slot code) (slot message (type STRING)))
(deftemplate body-restriction (slot body (type STRING)) (slot rule) (slot reason (type STRING)))

(deftemplate price-segment (slot code (type STRING)) (slot label (type STRING))
 (slot range-label (type STRING)) (slot min-exclusive (type INTEGER)) (slot max-inclusive (type INTEGER)))
(deffacts price-segments
(price-segment (code "1") (label "Доступный") (range-label "До 1,6 млн ₽ включительно") (min-exclusive 0) (max-inclusive 1600000))
(price-segment (code "2") (label "Средний") (range-label "Свыше 1,6 до 4 млн ₽ включительно") (min-exclusive 1600000) (max-inclusive 4000000))
(price-segment (code "3") (label "Высокий") (range-label "Свыше 4 млн ₽") (min-exclusive 4000000) (max-inclusive -1)))

(deftemplate question (slot id) (slot order) (slot text (type STRING)) (slot kind) (multislot choices))

(deftemplate type-evidence
 (slot rule) (slot body (type STRING))
 (slot criterion (allowed-symbols route passengers cargo size travel) (default route))
 (slot weight (type FLOAT) (range 0.0 1.0))
 (slot priority (type FLOAT) (default 1.0))
 (slot required (allowed-symbols yes no) (default no))
 (slot surface (default none))
 (multislot parents))

(deftemplate body-result (slot body (type STRING)) (slot score (type FLOAT))
 (slot share (type INTEGER) (default 0))
 (slot route-score (type FLOAT)) (slot passenger-score (type FLOAT))
 (slot cargo-score (type FLOAT)) (slot size-score (type FLOAT)) (slot travel-score (type FLOAT)))

(deftemplate car (slot code (type STRING)) (slot body (type STRING)) (slot name (type STRING))
 (slot group) (slot new-price (type INTEGER)) (slot used-price (type INTEGER))
 (slot seats (type INTEGER) (default -1))
 (slot transmission (type STRING)) (slot weight (type FLOAT))
 (slot rear-sliding-doors (allowed-symbols yes no) (default no))
 (slot generation (type STRING) (default "")) (slot source (type STRING) (default ""))
 (slot price-date (type STRING) (default "")))

(deftemplate candidate (slot car (type STRING)) (slot body (type STRING)) (slot score (type FLOAT)) (slot rule))

(deftemplate offer (slot id (type STRING)) (slot car (type STRING)) (slot kind) (slot price (type INTEGER)) (slot score (type FLOAT))
 (slot rear-access-match (allowed-symbols yes no) (default no)))

(deftemplate rejection (slot offer (type STRING)) (slot rule) (slot reason (type STRING)))

(deftemplate uncertainty (slot offer (type STRING)) (slot rule) (slot reason (type STRING)))

(deftemplate result (slot offer (type STRING)) (slot car (type STRING)) (slot kind) (slot price) (slot score) (slot status)
 (slot rear-access-match (allowed-symbols yes no)))

(deffacts initial (run-mode (value console)) (phase (value collect)))

(deffacts questions
(question (id q_routes) (order 0) (text "По каким дорогам вы будете ездить? Можно выбрать несколько вариантов. city — Городские улицы; highway — Трасса; rough — Разбитый асфальт; gravel — Укатанная грунтовка или гравий; offroad — Глубокие колеи, грязь или крутые грунтовые подъёмы. Введите варианты через пробел.") (kind multiple) (choices city highway rough gravel offroad))
(question (id q_main_route) (order 1) (text "Где будет проходить большая часть поездок? city — Городские улицы; highway — Трасса; rough — Разбитый асфальт; gravel — Укатанная грунтовка или гравий; offroad — Глубокие колеи, грязь или крутые грунтовые подъёмы; mixed — Примерно поровну.") (kind choice) (choices city highway rough gravel offroad mixed))
(question (id q_rough) (order 2) (text "Нужно ли проезжать участки с разбитым асфальтом? required — Обязательно проезжать; preferred — Можно объехать, но хотелось бы проезжать; avoid — Можно исключить из маршрута.") (kind choice) (choices required preferred avoid))
(question (id q_offroad) (order 4) (text "Нужно ли проезжать глубокие колеи, грязь или крутые грунтовые подъёмы? required — Обязательно проезжать; preferred — Можно объехать, но хотелось бы проезжать; avoid — Можно исключить из маршрута.") (kind choice) (choices required preferred avoid))
(question (id q_long_trips) (order 5) (text "Планируете часто ездить на дальние расстояния? yes — Да; no — Нет.") (kind choice) (choices yes no))
(question (id n_seats) (order 6) (text "Сколько мест обязательно нужно в поездке, включая водителя? Допустимые значения: 1–9.") (kind integer) (choices 1 9))
(question (id q_access) (order 7) (text "Нужно ли, чтобы пассажирам было легко садиться на задний ряд и выходить? yes — Да; no — Нет.") (kind choice) (choices yes no))
(question (id q_cargo) (order 8) (text "Какой груз нужно регулярно перевозить? bags — Обычные сумки и чемоданы; long — Длинные вещи в закрытом салоне или багажнике; bulky — Крупные коробки или высокий багаж в закрытом отсеке; platform — Груз, для которого нужна отдельная платформа.") (kind choice) (choices bags long bulky platform))
(question (id n_cargo_seats) (order 9) (text "Сколько мест нужно сохранить при перевозке этого груза, включая водителя? Допустимые значения: 1–9.") (kind integer) (choices 1 9))
(question (id q_size) (order 10) (text "Какие габариты рассматриваете? none — Нет ограничений; compact — Желательно компактнее.") (kind choice) (choices none compact))
(question (id q_price_segment) (order 11) (text "В каком ценовом диапазоне рассматриваете покупку? 1 — Доступный — До 1,6 млн ₽ включительно; 2 — Средний — Свыше 1,6 до 4 млн ₽ включительно; 3 — Высокий — Свыше 4 млн ₽.") (kind choice) (choices 1 2 3))
(question (id q_condition) (order 12) (text "Новый или подержанный автомобиль? 1 — Только новый; 2 — Только подержанный; 3 — Рассматриваю оба варианта.") (kind choice) (choices 1 2 3))
(question (id q_transmission) (order 13) (text "Какая коробка передач подходит? 1 — Механическая; 2 — Автомат; 3 — Любая.") (kind choice) (choices 1 2 3))
(question (id q_fuel) (order 14) (text "Меньший расход топлива — важный приоритет? yes — Да; no — Нет.") (kind choice) (choices yes no))
(question (id q_sport) (order 15) (text "Важны динамика и спортивный характер? yes — Да; no — Нет.") (kind choice) (choices yes no))
(question (id q_snow) (order 16) (text "Нужна эксплуатация в снежную зиму или гололёд? yes — Да; no — Нет.") (kind choice) (choices yes no))
)

(deffunction answer-value (?key)
 (bind ?values (find-all-facts ((?a answer)) (eq ?a:question ?key)))
 (if (eq (length$ ?values) 0) then (return "skip"))
 (return (fact-slot-value (nth$ 1 ?values) value)))

(deffunction road-question (?road)
 (switch ?road
  (case rough then q_rough)
  (case offroad then q_offroad)
  (default q_routes)))

(deffunction skipped-answer (?key)
 (bind ?routes (explode$ (answer-value q_routes)))
 (if (and (eq ?key q_main_route) (= (length$ ?routes) 1))
  then (return (str-cat (nth$ 1 ?routes))))
 (foreach ?road (create$ rough offroad)
  (if (and (eq ?key (road-question ?road)) (not (member$ ?road ?routes)))
   then (return "skip")))
 (if (and (eq ?key q_access) (< (string-to-field (answer-value n_seats)) 3)) then (return "no"))
 (if (and (eq ?key n_cargo_seats) (not (member$ (answer-value q_cargo) (create$ "long" "bulky"))))
  then (return "0"))
 (return FALSE))

(deffunction ask-value (?key ?text ?kind $?choices)
 (if (eq ?key q_main_route) then (bind ?choices (create$ (explode$ (answer-value q_routes)) mixed)))
 (if (and (member$ ?key (create$ q_rough q_offroad))
          (eq ?key (road-question (string-to-field (answer-value q_main_route)))))
  then (bind ?choices (delete-member$ ?choices avoid)))
 (if (eq ?key n_cargo_seats) then (bind ?choices (create$ 1 (string-to-field (answer-value n_seats)))))
 (while TRUE do
  (printout t ?text crlf)
  (if (eq ?kind integer) then (printout t "Диапазон: " (implode$ ?choices) crlf)
   else (printout t "Доступно: " (implode$ ?choices) crlf))
  (printout t "> ")
  (if (eq ?kind multiple) then
   (bind ?line (readline))
   (if (eq ?line EOF) then (return EOF))
   (bind ?values (explode$ ?line))
   (if (and (> (length$ ?values) 0) (subsetp ?values ?choices))
    then (return (implode$ (intersection$ ?choices ?values))))
  else
   (bind ?v (read))
   (if (eq ?v EOF) then (return EOF))
   (if (or (and (eq ?kind choice) (member$ ?v ?choices))
           (and (eq ?kind integer) (integerp ?v) (>= ?v (nth$ 1 ?choices)) (<= ?v (nth$ 2 ?choices))))
    then (return (str-cat ?v))))
  (printout t "Недопустимое значение. Повторите ввод." crlf)))

(defrule S-collect
 (run-mode (value ?mode)) (phase (value collect))
 (question (id ?id) (order ?order) (text ?text) (kind ?kind) (choices $?choices))
 (not (answer (question ?id)))
 (not (and (question (id ?prior) (order ?n&:(< ?n ?order))) (not (answer (question ?prior)))))
 =>
 (bind ?value (skipped-answer ?id))
 (if (and (eq ?value FALSE) (eq ?mode console)) then
  (bind ?value (ask-value ?id ?text ?kind ?choices)))
 (if (or (eq ?value EOF) (eq ?value FALSE)) then
  (if (eq ?mode console) then (printout t "Консультация прервана." crlf))
  (halt)
 else (assert (answer (question ?id) (value ?value)))))

(defrule S-ready
 (declare (salience -10)) ?p <- (phase (value collect))
 (not (and (question (id ?id)) (not (answer (question ?id)))))
 => (modify ?p (value types)))

(deftemplate route (slot surface) (slot use) (slot main))
(deftemplate route-match (slot surface) (slot body) (slot weight))
(deftemplate body-class (slot body) (slot max-seats))

(deffacts body-profiles
 (body-class (body "Sedan") (max-seats 5))
 (body-class (body "Hatchback") (max-seats 5))
 (body-class (body "Liftback") (max-seats 5))
 (body-class (body "Station Wagon") (max-seats 7))
 (body-class (body "Minivan") (max-seats 9))
 (body-class (body "Crossover") (max-seats 7))
 (body-class (body "SUV") (max-seats 8))
 (body-class (body "Pickup") (max-seats 5))
 (route-match (surface city) (body "Hatchback") (weight 0.62))
 (route-match (surface city) (body "Sedan") (weight 0.54))
 (route-match (surface city) (body "Liftback") (weight 0.55))
 (route-match (surface city) (body "Station Wagon") (weight 0.49))
 (route-match (surface city) (body "Crossover") (weight 0.50))
 (route-match (surface city) (body "SUV") (weight 0.42))
 (route-match (surface city) (body "Minivan") (weight 0.45))
 (route-match (surface highway) (body "Sedan") (weight 0.63))
 (route-match (surface highway) (body "Liftback") (weight 0.60))
 (route-match (surface highway) (body "Station Wagon") (weight 0.59))
 (route-match (surface highway) (body "Crossover") (weight 0.55))
 (route-match (surface highway) (body "SUV") (weight 0.52))
 (route-match (surface highway) (body "Minivan") (weight 0.47))
 (route-match (surface highway) (body "Hatchback") (weight 0.48))
 (route-match (surface rough) (body "Crossover") (weight 0.66))
 (route-match (surface rough) (body "SUV") (weight 0.52))
 (route-match (surface rough) (body "Station Wagon") (weight 0.48))
 (route-match (surface rough) (body "Sedan") (weight 0.44))
 (route-match (surface rough) (body "Liftback") (weight 0.44))
 (route-match (surface rough) (body "Minivan") (weight 0.42))
 (route-match (surface rough) (body "Hatchback") (weight 0.42))
 (route-match (surface gravel) (body "Crossover") (weight 0.67))
 (route-match (surface gravel) (body "SUV") (weight 0.55))
 (route-match (surface gravel) (body "Station Wagon") (weight 0.50))
 (route-match (surface gravel) (body "Sedan") (weight 0.44))
 (route-match (surface gravel) (body "Liftback") (weight 0.44))
 (route-match (surface gravel) (body "Minivan") (weight 0.44))
 (route-match (surface gravel) (body "Hatchback") (weight 0.42))
 (route-match (surface offroad) (body "SUV") (weight 0.74))
 (route-match (surface city) (body "Pickup") (weight 0.43))
 (route-match (surface highway) (body "Pickup") (weight 0.51))
 (route-match (surface rough) (body "Pickup") (weight 0.59))
 (route-match (surface gravel) (body "Pickup") (weight 0.63))
 (route-match (surface offroad) (body "Pickup") (weight 0.74)))

(defrule type_routes
 (phase (value types)) (answer (question q_routes) (value ?roads))
 (answer (question q_main_route) (value ?main))
 =>
 (foreach ?road (explode$ ?roads)
  (bind ?key (road-question ?road))
  (bind ?use (if (eq ?key q_routes) then "planned" else (answer-value ?key)))
  (if (neq ?use "avoid") then
   (assert (route (surface ?road) (use ?use)
                  (main (if (or (eq ?main "mixed") (eq ?main (str-cat ?road))) then yes else no)))))))

(defrule type_route_match
 (phase (value types))
 (route (surface ?road) (use ?use) (main ?main))
 (route-match (surface ?road) (body ?body) (weight ?weight))
 (answer (question q_cargo) (value ?cargo))
 (test (or (neq ?body "Pickup") (eq ?cargo "platform")))
 (test (or (neq ?body "SUV") (not (member$ ?road (create$ city highway)))
           (member$ (answer-value q_rough) (create$ "required" "preferred"))
           (member$ gravel (explode$ (answer-value q_routes)))
           (member$ (answer-value q_offroad) (create$ "required" "preferred"))))
 =>
 (bind ?key (road-question ?road))
 (bind ?parents (if (eq ?key q_routes) then (create$ q_routes q_main_route) else (create$ q_routes q_main_route ?key)))
 (if (eq ?body "Pickup") then (bind ?parents (create$ ?parents q_cargo)))
 (assert (type-evidence (rule type_route_match) (body ?body) (criterion route)
    (parents ?parents) (surface ?road)
    (weight ?weight)
    (priority (if (eq ?use "required") then 4.0 else (if (eq ?main yes) then 3.0
      else (if (eq ?use "preferred") then 0.5 else 1.0))))
    (required (if (eq ?use "required") then yes else no)))))

(defrule type_three_rows
 (phase (value types)) (answer (question n_seats) (value ?n&:(> (string-to-field ?n) 5)))
 (body-class (body ?body&"Minivan"|"Crossover"|"SUV") (max-seats ?max&:(>= ?max (string-to-field ?n))))
 =>
 (assert (type-evidence (rule type_three_rows) (body ?body) (criterion passengers)
    (weight (if (eq ?body "Minivan") then 0.25 else 0.10)) (parents n_seats))))

(defrule type_rear_access
 (phase (value types)) (answer (question q_access) (value "yes"))
 =>
 (assert (type-evidence (rule type_rear_access) (body "Minivan") (criterion passengers) (weight 0.22) (parents q_access n_seats))))

(deftemplate cargo-match
 (slot body) (slot long) (slot bulky) (slot full) (slot many))

(deffacts cargo-profiles
 (cargo-match (body "Station Wagon") (long 0.25) (bulky 0.17) (full 0.17) (many 0.17))
 (cargo-match (body "Minivan") (long 0.16) (bulky 0.16) (full 0.25) (many 0.25))
 (cargo-match (body "Liftback") (long 0.08) (bulky 0.15) (full 0.08) (many 0.08))
 (cargo-match (body "Hatchback") (long 0.05) (bulky 0.12) (full 0.05) (many 0.05))
 (cargo-match (body "Crossover") (long 0.10) (bulky 0.10) (full 0.10) (many 0.10))
 (cargo-match (body "SUV") (long 0.10) (bulky 0.10) (full 0.10) (many 0.10)))

(defrule type_cargo_loading
 (phase (value types)) (answer (question q_cargo) (value ?cargo&"long"|"bulky"))
 (answer (question n_seats) (value ?seats))
 (answer (question n_cargo_seats) (value ?occupied))
 (cargo-match (body ?body) (long ?long) (bulky ?bulky) (full ?full) (many ?many))
 =>
 (bind ?weight ?long)
 (if (eq ?cargo "bulky") then
  (bind ?weight (if (eq ?occupied ?seats) then ?full else ?bulky)))
 (if (>= (string-to-field ?occupied) 5) then (bind ?weight ?many))
 (assert (type-evidence (rule type_cargo_loading) (body ?body) (criterion cargo)
    (weight ?weight) (parents q_cargo n_cargo_seats n_seats))))

(defrule type_platform_cargo
 (phase (value types)) (answer (question q_cargo) (value "platform"))
 =>
 (assert (type-evidence (rule type_platform_cargo) (body "Pickup") (criterion cargo) (weight 0.20) (parents q_cargo))))

(defrule type_compact
 (phase (value types)) (answer (question q_size) (value "compact"))
 =>
 (assert (type-evidence (rule type_compact) (body "Hatchback") (criterion size) (weight 0.12) (parents q_size))))

(defrule type_long_trip
 (phase (value types)) (exists (route))
 (answer (question q_long_trips) (value "yes"))
 (body-class (body ?body&"Sedan"|"Liftback"|"Station Wagon"|"Crossover"|"SUV"|"Minivan"))
 =>
 (assert (type-evidence (rule type_long_trip) (body ?body) (criterion travel) (weight 0.06) (parents q_long_trips))))

(deffunction body-bonus (?rule ?body ?criterion ?weight $?parents)
 (assert (type-evidence (rule ?rule) (body ?body) (criterion ?criterion)
          (weight ?weight) (parents ?parents))))

(defrule type_compact_city_hatchback
 (phase (value types)) (answer (question q_size) (value "compact"))
 (route (surface city) (main yes))
 =>
 (body-bonus type_compact_city_hatchback "Hatchback" size 0.16
   q_size q_routes q_main_route))

(defrule type_compact_loading_hatchback
 (phase (value types)) (answer (question q_size) (value "compact"))
 (answer (question q_cargo) (value "bulky"))
 (answer (question n_cargo_seats) (value "1"|"2"))
 =>
 (body-bonus type_compact_loading_hatchback "Hatchback" size 0.18
   q_size q_cargo n_cargo_seats))

(defrule type_compact_loading_liftback
 (phase (value types)) (answer (question q_size) (value "compact"))
 (answer (question q_cargo) (value "bulky"))
 (answer (question n_cargo_seats) (value "1"|"2"|"3"))
 =>
 (body-bonus type_compact_loading_liftback "Liftback" size 0.08
   q_size q_cargo n_cargo_seats))

(defrule type_compact_mixed_crossover
 (phase (value types)) (answer (question q_size) (value "compact"))
 (answer (question n_seats) (value "1"|"2"|"3"|"4"))
 (exists (route (surface rough|gravel)))
 =>
 (body-bonus type_compact_mixed_crossover "Crossover" size 0.09
   q_size n_seats q_routes))

(defrule type_compact_city_sedan
 (phase (value types)) (answer (question q_size) (value "compact"))
 (answer (question q_cargo) (value "bags"))
 (answer (question n_seats) (value "1"|"2"|"3"))
 (route (surface city) (main yes))
 =>
 (body-bonus type_compact_city_sedan "Sedan" size 0.07
   q_size q_cargo n_seats q_routes q_main_route))

(defrule type_travel_highway_sedan
 (phase (value types)) (answer (question q_long_trips) (value "yes"))
 (answer (question q_main_route) (value "highway"))
 (answer (question q_cargo) (value "bags"))
 =>
 (body-bonus type_travel_highway_sedan "Sedan" travel 0.09
   q_long_trips q_routes q_main_route q_cargo))

(defrule type_travel_long_cargo_wagon
 (phase (value types)) (answer (question q_long_trips) (value "yes"))
 (answer (question q_cargo) (value "long"))
 (answer (question n_cargo_seats) (value "1"|"2"|"3"|"4"))
 =>
 (body-bonus type_travel_long_cargo_wagon "Station Wagon" travel 0.12
   q_long_trips q_cargo n_cargo_seats))

(defrule type_travel_bulky_liftback
 (phase (value types)) (answer (question q_long_trips) (value "yes"))
 (answer (question q_cargo) (value "bulky"))
 (answer (question n_cargo_seats) (value "1"|"2"|"3"))
 =>
 (body-bonus type_travel_bulky_liftback "Liftback" travel 0.11
   q_long_trips q_cargo n_cargo_seats))

(defrule type_travel_family_minivan
 (phase (value types)) (answer (question q_long_trips) (value "yes"))
 (answer (question n_seats) (value ?n&:(> (string-to-field ?n) 5)))
 =>
 (body-bonus type_travel_family_minivan "Minivan" travel 0.14
   q_long_trips n_seats))

(defrule type_travel_uneven_crossover
 (phase (value types)) (answer (question q_long_trips) (value "yes"))
 (answer (question q_main_route) (value "rough"|"gravel"))
 =>
 (body-bonus type_travel_uneven_crossover "Crossover" travel 0.09
   q_long_trips q_routes q_main_route))

(defrule type_cargo_third_row_minivan
 (phase (value types)) (answer (question q_cargo) (value "bulky"))
 (answer (question n_cargo_seats) (value ?n&:(> (string-to-field ?n) 5)))
 =>
 (body-bonus type_cargo_third_row_minivan "Minivan" cargo 0.31
   q_cargo n_cargo_seats))

(defrule type_cargo_passengers_wagon
 (phase (value types)) (answer (question q_cargo) (value "bulky"))
 (answer (question n_cargo_seats) (value "3"|"4"))
 =>
 (body-bonus type_cargo_passengers_wagon "Station Wagon" cargo 0.20
   q_cargo n_cargo_seats))

(defrule type_cargo_uneven_crossover
 (phase (value types)) (answer (question q_cargo) (value "bulky"))
 (answer (question n_cargo_seats) (value "3"|"4"|"5"))
 (exists (route (surface rough|gravel)))
 =>
 (body-bonus type_cargo_uneven_crossover "Crossover" cargo 0.16
   q_cargo n_cargo_seats q_routes))

(defrule type_access_third_row_minivan
 (phase (value types)) (answer (question q_access) (value "yes"))
 (answer (question n_seats) (value ?n&:(> (string-to-field ?n) 5)))
 =>
 (body-bonus type_access_third_row_minivan "Minivan" passengers 0.30
   q_access n_seats))

(defrule type_access_uneven_crossover
 (phase (value types)) (answer (question q_access) (value "yes"))
 (answer (question n_seats) (value "3"|"4"|"5"))
 (exists (route (surface rough|gravel)))
 =>
 (body-bonus type_access_uneven_crossover "Crossover" passengers 0.11
   q_access n_seats q_routes))


(defrule restrict_offroad_body
 (phase (value types)) (route (surface offroad) (use "required"))
 (body-class (body ?body&~"SUV"&~"Pickup"))
 =>
 (assert (body-restriction (body ?body) (rule restrict_offroad_body)
    (reason "Обязательный участок со сложным бездорожьем"))))

(defrule restrict_platform_body
 (phase (value types)) (answer (question q_cargo) (value "platform"))
 (body-class (body ?body&~"Pickup"))
 =>
 (assert (body-restriction (body ?body) (rule restrict_platform_body)
    (reason "Требуется отдельная грузовая платформа"))))

(defrule restrict_large_group_body
 (phase (value types)) (answer (question n_seats) (value ?n))
 (body-class (body ?body) (max-seats ?max&:(< ?max (string-to-field ?n))))
 =>
 (assert (body-restriction (body ?body) (rule restrict_large_group_body)
    (reason "Для этого кузова в системе нет компоновки с нужным количеством мест"))))

(defrule no_body_evidence
 (declare (salience -10)) (phase (value types))
 (not (and (type-evidence (criterion route) (body ?body)) (not (body-restriction (body ?body)))))
 =>
 (bind ?seats (string-to-field (answer-value n_seats)))
 (bind ?message (if (and (eq (answer-value q_cargo) "platform") (> ?seats 5))
   then "Требуются грузовая платформа и больше пяти мест. В системе нет пикапа с такой компоновкой."
   else (if (not (any-factp ((?section route)) TRUE))
    then "Все отмеченные участки исключены из маршрута. Оставьте хотя бы один участок для подбора."
    else "Среди восьми кузовов нет варианта для указанного сочетания участков, числа мест и груза. Проверьте обязательные условия.")))
 (assert (diagnostic (code unsupported_profile)
    (message ?message))))

(defrule S-aggregate
 (declare (salience -20)) ?p <- (phase (value types))
 =>
 (do-for-all-facts ((?class body-class)) (not (any-factp ((?x body-restriction)) (eq ?x:body ?class:body)))
  (bind ?weighted 0.0) (bind ?total-priority 0.0)
  (do-for-all-facts ((?e type-evidence)) (and (eq ?e:body ?class:body) (eq ?e:criterion route))
   (bind ?weighted (+ ?weighted (* ?e:weight ?e:priority)))
   (bind ?total-priority (+ ?total-priority ?e:priority)))
  (bind ?best (create$ 0.0 0.0 0.0 0.0))
  (do-for-all-facts ((?e type-evidence)) (and (eq ?e:body ?class:body) (neq ?e:criterion route))
   (bind ?i (member$ ?e:criterion (create$ passengers cargo size travel)))
   (bind ?best (replace$ ?best ?i ?i (max (nth$ ?i ?best) ?e:weight))))
  (if (> ?total-priority 0.0) then
   (bind ?route (/ ?weighted ?total-priority))
   (assert (body-result (body ?class:body) (score (min 1.0 (+ ?route (expand$ ?best))))
       (route-score ?route) (passenger-score (nth$ 1 ?best)) (cargo-score (nth$ 2 ?best))
       (size-score (nth$ 3 ?best)) (travel-score (nth$ 4 ?best))))))
 (modify ?p (value models)))

(deffunction worse-body (?left ?right)
 (bind ?a (fact-slot-value ?left score))
 (bind ?b (fact-slot-value ?right score))
 (if (neq ?a ?b) then (return (< ?a ?b)))
 (return (> (str-compare (fact-slot-value ?left body) (fact-slot-value ?right body)) 0)))

(deffunction has-catalog-result (?body)
 (return (any-factp ((?r result) (?c car)) (and (eq ?r:car ?c:code) (eq ?c:body ?body)))))

(defrule S-shortlist
 (declare (salience -20)) ?p <- (phase (value results))
 =>
 (bind ?ranked (sort worse-body (find-all-facts ((?b body-result)) TRUE)))
 (bind ?count (min 3 (length$ ?ranked)))
 (bind ?top (subseq$ ?ranked 1 ?count))
 (bind ?available FALSE)
 (progn$ (?body ?top)
  (if (has-catalog-result (fact-slot-value ?body body)) then (bind ?available TRUE)))
 (if (not ?available) then
  (bind ?with-models (sort worse-body (find-all-facts ((?b body-result)) (has-catalog-result ?b:body))))
  (if (> (length$ ?with-models) 0) then
   (bind ?count (min 3 (length$ ?with-models)))
   (bind ?top (subseq$ ?with-models 1 ?count))
   (assert (catalog-alternative))))
 (progn$ (?body ?ranked) (if (not (member$ ?body ?top)) then (retract ?body)))
 (do-for-all-facts ((?r result) (?c car)) (eq ?r:car ?c:code)
  (bind ?body ?c:body)
  (if (not (any-factp ((?b body-result)) (eq ?b:body ?body))) then (retract ?r)))
 (bind ?weights (create$))
 (loop-for-count (?i 1 ?count) do
  (bind ?weights (create$ ?weights (round (* 1000000 (fact-slot-value (nth$ ?i ?top) score))))))
 (if (> ?count 0) then
  (bind ?total (+ 0 (expand$ ?weights)))
  (bind ?remainders (create$))
  (bind ?left 100)
  (loop-for-count (?i 1 ?count) do
   (bind ?scaled (* 100 (nth$ ?i ?weights)))
   (bind ?share (div ?scaled ?total))
   (modify (nth$ ?i ?top) (share ?share))
   (bind ?left (- ?left ?share))
   (bind ?remainders (create$ ?remainders (mod ?scaled ?total))))
  (loop-for-count (?i 1 ?left) do
   (bind ?position (member$ (max (expand$ ?remainders)) ?remainders))
   (bind ?body (nth$ ?position ?top))
   (modify ?body (share (+ 1 (fact-slot-value ?body share))))
   (bind ?remainders (replace$ ?remainders ?position ?position -1))))
 (modify ?p (value finish)))

(defrule model_candidate
 (phase (value models)) (body-result (body ?body) (score ?score))
 (car (code ?id) (body ?body) (group ?group) (weight ?weight))
 => (assert (candidate (car ?id) (body ?body) (score (* ?score ?weight)) (rule ?group))))

(defrule S-models-done
 (declare (salience -20)) ?p <- (phase (value models)) => (modify ?p (value offers)))

(defrule S-offer-new
 (phase (value offers)) (candidate (car ?id) (score ?s))
 (car (code ?id) (new-price ?price&:(> ?price 0)))
 (answer (question q_condition) (value ?v&~"2"))
 => (assert (offer (id (str-cat ?id "-new")) (car ?id) (kind new) (price ?price) (score ?s))))

(defrule S-offer-used
 (phase (value offers)) (candidate (car ?id) (score ?s))
 (car (code ?id) (used-price ?price&:(> ?price 0)))
 (answer (question q_condition) (value ?v&~"1"))
 => (assert (offer (id (str-cat ?id "-used")) (car ?id) (kind used) (price ?price) (score ?s))))

(defrule S-offers-done
 (declare (salience -20)) ?p <- (phase (value offers)) => (modify ?p (value check)))

(defrule filter_price_segment
 (phase (value check)) (offer (id ?id) (price ?price))
 (answer (question q_price_segment) (value ?code))
 (price-segment (code ?code) (min-exclusive ?lo) (max-inclusive ?hi))
 (test (or (<= ?price ?lo) (and (> ?hi 0) (> ?price ?hi))))
 => (assert (rejection (offer ?id) (rule filter_price_segment)
 (reason "Ориентировочная цена вне выбранного диапазона"))))

(defrule filter_transmission
 (phase (value check)) (offer (id ?id) (car ?cid)) (car (code ?cid) (transmission ?t))
 (answer (question q_transmission) (value ?v&~"3"))
 (test (and (neq ?t "BOTH") (or (and (eq ?v "1") (neq ?t "MT")) (and (eq ?v "2") (neq ?t "AT")))))
 => (assert (rejection (offer ?id) (rule filter_transmission) (reason "Не подходит коробка передач"))))

(defrule filter_seats
 (phase (value check)) (offer (id ?id) (car ?cid)) (car (code ?cid) (seats ?s&:(> ?s 0)))
 (answer (question n_seats) (value ?n)) (test (< ?s (string-to-field ?n)))
 => (assert (rejection (offer ?id) (rule filter_seats) (reason "Недостаточно мест"))))

(defrule check_unknown_seats
 (phase (value check)) (offer (id ?id) (car ?cid)) (car (code ?cid) (seats -1))
 => (assert (uncertainty (offer ?id) (rule check_unknown_seats) (reason "Не указано число мест конкретной модификации"))))

(defrule check_offroad_modification
 (phase (value check)) (offer (id ?id))
 (route (surface offroad) (use "required"))
 => (assert (uncertainty (offer ?id) (rule check_offroad_modification)
      (reason "Пригодность модификации для бездорожья не описана в каталоге и требует проверки"))))

(defrule check_preferred_offroad
 (phase (value check)) (offer (id ?id))
 (route (surface offroad) (use "preferred"))
 => (assert (uncertainty (offer ?id) (rule check_preferred_offroad)
      (reason "Если выбирать маршрут без объезда, пригодность модификации для бездорожья нужно проверить"))))

(defrule prefer_rear_sliding_doors
 (declare (salience 10))
 (phase (value check))
 ?offer <- (offer (car ?cid) (rear-access-match no))
 (car (code ?cid) (rear-sliding-doors yes))
 (answer (question q_access) (value "yes"))
 => (modify ?offer (rear-access-match yes)))

(defrule check_gravel_modification
 (phase (value check)) (offer (id ?id)) (route (surface gravel))
 => (assert (uncertainty (offer ?id) (rule check_gravel_modification)
      (reason "Пригодность модификации для грунтовки требует проверки"))))

(defrule check_cargo_space
 (phase (value check)) (offer (id ?id))
 (answer (question q_cargo) (value "long"|"bulky"))
 (answer (question n_cargo_seats) (value ?n&:(<= (string-to-field ?n) 5)))
 => (assert (uncertainty (offer ?id) (rule check_cargo_space)
      (reason "Размеры грузового пространства и допустимая загрузка требуют проверки"))))

(defrule check_cargo_with_third_row
 (phase (value check)) (offer (id ?id))
 (answer (question q_cargo) (value "long"|"bulky"))
 (answer (question n_cargo_seats) (value ?n&:(> (string-to-field ?n) 5)))
 => (assert (uncertainty (offer ?id) (rule check_cargo_with_third_row)
      (reason "Измерьте грузовое пространство при поднятом третьем ряде"))))

(defrule check_platform_capacity
 (phase (value check)) (offer (id ?id))
 (answer (question q_cargo) (value "platform"))
 => (assert (uncertainty (offer ?id) (rule check_platform_capacity)
      (reason "Сверьте размеры платформы и грузоподъёмность выбранной модификации с грузом"))))

(defrule check_winter_modification
 (phase (value check)) (offer (id ?id))
 (answer (question q_snow) (value "yes"))
 => (assert (uncertainty (offer ?id) (rule check_winter_modification)
      (reason "Зимняя пригодность не определяется кузовом: в каталоге нет данных для её подтверждения"))))

(defrule check_rough_roads_modification
 (phase (value check)) (offer (id ?id))
 (route (surface rough) (use "required"))
 => (assert (uncertainty (offer ?id) (rule check_rough_roads_modification)
      (reason "Клиренс и пригодность модификации для плохих дорог требуют проверки"))))

(defrule check_fuel_consumption
 (phase (value check)) (offer (id ?id))
 (answer (question q_fuel) (value "yes"))
 => (assert (uncertainty (offer ?id) (rule check_fuel_consumption)
      (reason "В каталоге нет расхода топлива: экономичность конкретного автомобиля не подтверждена"))))

(defrule check_sport_characteristics
 (phase (value check)) (offer (id ?id))
 (answer (question q_sport) (value "yes"))
 => (assert (uncertainty (offer ?id) (rule check_sport_characteristics)
      (reason "В каталоге нет динамических характеристик: спортивный характер модели не подтверждён"))))

(defrule check_transmission_variant
 (phase (value check)) (offer (id ?id) (car ?cid))
 (car (code ?cid) (transmission "BOTH"))
 (answer (question q_transmission) (value ?v&~"3"))
 => (assert (uncertainty (offer ?id) (rule check_transmission_variant)
      (reason "У модели бывают разные коробки: нужно выбрать подходящую модификацию"))))

(defrule S-check-done
 (declare (salience -20)) ?p <- (phase (value check)) => (modify ?p (value results)))

(defrule S-confirmed-result
 (phase (value results)) (offer (id ?id) (car ?cid) (kind ?k) (price ?p) (score ?s) (rear-access-match ?rear))
 (not (rejection (offer ?id))) (not (uncertainty (offer ?id)))
 => (assert (result (offer ?id) (car ?cid) (kind ?k) (price ?p) (score ?s) (status confirmed) (rear-access-match ?rear))))

(defrule S-provisional-result
 (phase (value results)) (offer (id ?id) (car ?cid) (kind ?k) (price ?p) (score ?s) (rear-access-match ?rear))
 (not (rejection (offer ?id))) (exists (uncertainty (offer ?id)))
 => (assert (result (offer ?id) (car ?cid) (kind ?k) (price ?p) (score ?s) (status provisional) (rear-access-match ?rear))))

(deffunction better (?a ?b)
 (if (eq ?b FALSE) then (return TRUE))
 (bind ?as (fact-slot-value ?a status)) (bind ?bs (fact-slot-value ?b status))
 (if (neq ?as ?bs) then (return (eq ?as confirmed)))
 (bind ?av (fact-slot-value ?a score)) (bind ?bv (fact-slot-value ?b score))
 (if (neq ?av ?bv) then (return (> ?av ?bv)))
 (bind ?ar (fact-slot-value ?a rear-access-match)) (bind ?br (fact-slot-value ?b rear-access-match))
 (if (neq ?ar ?br) then (return (eq ?ar yes)))
 (bind ?ap (fact-slot-value ?a price)) (bind ?bp (fact-slot-value ?b price))
 (if (neq ?ap ?bp) then (return (< ?ap ?bp)))
 (return (< (str-compare (fact-slot-value ?a offer) (fact-slot-value ?b offer)) 0)))

(deffunction body-label (?body)
 (switch ?body
  (case "Sedan" then "Седан")
  (case "Hatchback" then "Хэтчбек")
  (case "Crossover" then "Кроссовер")
  (case "SUV" then "Внедорожник")
  (case "Pickup" then "Пикап")
  (case "Minivan" then "Минивэн")
  (case "Station Wagon" then "Универсал")
  (case "Liftback" then "Лифтбек")
  (default ?body)))

(deffunction kind-label (?kind)
 (if (eq ?kind new) then (return "Новый") else (return "Подержанный")))

(deffunction status-label (?status)
 (if (eq ?status confirmed) then (return "Условия, проверяемые каталогом, подтверждены")
  else (return "Предварительный вариант")))

(deffunction print-types ()
 (printout t crlf "=== РЕКОМЕНДАЦИИ ПО КУЗОВУ ===" crlf)
 (bind ?ranked (sort worse-body (find-all-facts ((?b body-result)) TRUE)))
 (if (= (length$ ?ranked) 0) then (printout t "Подходящий тип кузова не определён." crlf))
 (foreach ?body ?ranked
  (printout t (body-label (fact-slot-value ?body body)) ": " (fact-slot-value ?body share) "%" crlf)))

(deffunction print-results ()
 (printout t crlf "=== ВЫБРАННЫЙ ЦЕНОВОЙ ДИАПАЗОН ===" crlf)
 (do-for-all-facts ((?a answer)) (eq ?a:question q_price_segment)
  (do-for-all-facts ((?b price-segment)) (eq ?b:code ?a:value)
   (printout t ?b:label " | " ?b:range-label crlf)))
 (printout t "В каталоге указаны цены на дату проверки источника." crlf)
 (do-for-all-facts ((?d diagnostic)) TRUE (printout t ?d:message crlf))
 (if (any-factp ((?x catalog-alternative)) TRUE) then
  (printout t "Для первых кузовов каталог пуст. Показаны другие подходящие кузова с примерами." crlf))
 (if (any-factp ((?a answer)) (and (eq ?a:question q_snow) (eq ?a:value "yes"))) then
  (printout t "Снежная зима не выбирает кузов автоматически: пригодность модификации требует отдельной проверки." crlf))
 (print-types)
 (printout t crlf "=== ДЕТАЛИЗАЦИЯ ПРАВИЛ ===" crlf)
 (do-for-all-facts ((?b body-result)) TRUE
  (printout t (body-label ?b:body) " | итоговый коэффициент: " ?b:score crlf)
  (do-for-all-facts ((?e type-evidence)) (eq ?e:body ?b:body)
   (printout t "  " ?e:rule " [" ?e:criterion "]: " (implode$ ?e:parents) " -> " (body-label ?e:body) " | " ?e:weight crlf)))
 (printout t crlf "=== ДО ТРЁХ МОДЕЛЕЙ ===" crlf)
 (bind ?seen (create$)) (bind ?count 0)
 (loop-for-count (?i 1 3) do
  (bind ?best FALSE)
  (do-for-all-facts ((?r result)) (not (member$ ?r:car ?seen))
   (if (better ?r ?best) then (bind ?best ?r)))
  (if (neq ?best FALSE) then
   (bind ?count (+ ?count 1)) (bind ?cid (fact-slot-value ?best car))
   (bind ?seen (create$ ?seen ?cid)) (bind ?oid (fact-slot-value ?best offer))
   (bind ?price (* 10000 (div (+ (fact-slot-value ?best price) 5000) 10000)))
   (do-for-all-facts ((?c car)) (eq ?c:code ?cid)
    (printout t ?count ". " ?c:name " | " (kind-label (fact-slot-value ?best kind)) " | ≈ " ?price
     " RUB | рейтинг: " (format nil "%.1f" (* 100.0 (fact-slot-value ?best score))) " балла из 100 | " (status-label (fact-slot-value ?best status)) crlf))
   (do-for-all-facts ((?u uncertainty)) (eq ?u:offer ?oid) (printout t "  Уточнить: " ?u:reason crlf))))
 (if (= ?count 0) then (printout t "Нет вариантов в каталоге при заданных условиях." crlf))
 (printout t "Предварительные варианты требуют проверки указанных условий." crlf)
 (printout t crlf "=== ИСКЛЮЧЁННЫЕ КУЗОВА ===" crlf)
 (do-for-all-facts ((?x body-restriction)) TRUE
  (printout t (body-label ?x:body) " | " ?x:reason crlf))
 (printout t crlf "=== ИСКЛЮЧЁННЫЕ ВАРИАНТЫ ===" crlf)
 (do-for-all-facts ((?r rejection)) TRUE (printout t ?r:offer " | " ?r:rule " | " ?r:reason crlf)))

(defrule S-done
 ?p <- (phase (value finish))
 => (modify ?p (value done))
 (if (any-factp ((?m run-mode)) (eq ?m:value console)) then (print-results)))
