"use strict";
(() => {
  const form = document.getElementById("booking");
  if (!form) return;
  const $ = (id) => document.getElementById(id);
  const MONTHS = ["Январь", "Февраль", "Март", "Апрель", "Май", "Июнь", "Июль", "Август",
    "Сентябрь", "Октябрь", "Ноябрь", "Декабрь"];
  const today = form.dataset.today;
  const last = form.dataset.last;
  const monthKey = (year, month) => `${year}-${String(month + 1).padStart(2, "0")}`;
  let [year, month] = today.split("-").map(Number);
  month -= 1;
  let version = 0; // отбрасываем ответы на устаревшие запросы
  let slotVersion = 0;
  let autoAdvance = true;

  const checked = (name) => form.querySelector(`input[name="${name}"]:checked`);
  const service = () => $("service").selectedOptions[0];
  const humanDate = (iso) => iso.split("-").reverse().join(".");

  function updateSummary() {
    const option = service();
    $("sum-pet").textContent = checked("pet_id")?.dataset.name || "—";
    $("sum-service").textContent = option.value ? option.dataset.name : "—";
    $("sum-doctor").textContent = checked("doctor_id")?.dataset.name || "—";
    $("sum-when").textContent = $("time").value ? `${humanDate($("date").value)}, ${$("time").value}` : "—";
    $("sum-duration").textContent = option.value ? `${option.dataset.duration} мин` : "—";
    $("sum-price").textContent = option.value ? option.dataset.price : "—";
    $("submit").disabled = !(checked("pet_id") && option.value && checked("doctor_id") && $("time").value);
  }

  function filterDoctors() {
    const id = service().value;
    let visible = 0;
    form.querySelectorAll(".doctor-choice").forEach((card) => {
      const fits = !id || card.dataset.services.split(",").includes(id);
      card.hidden = !fits;
      if (fits) visible += 1;
      else card.querySelector("input").checked = false;
    });
    $("no-doctors").hidden = visible > 0;
  }

  function clearSlots(hint) {
    slotVersion += 1;
    $("date").value = "";
    $("time").value = "";
    $("times").replaceChildren();
    $("slot-title").textContent = "Свободное время";
    $("slot-hint").textContent = hint;
    updateSummary();
  }

  async function getJson(url, params) {
    const response = await fetch(`${url}?${new URLSearchParams(params)}`,
      { headers: { Accept: "application/json" } });
    const type = response.headers.get("content-type") || "";
    if (!type.includes("json")) throw new Error("Сессия истекла. Обновите страницу.");
    const data = await response.json();
    if (!response.ok) throw new Error(data.error || "Не удалось загрузить данные.");
    return data;
  }

  const ready = () => service().value && checked("doctor_id");
  const params = (extra) => ({ doctor_id: checked("doctor_id").value, service_id: service().value, ...extra });

  function drawCalendar(available) {
    const key = monthKey(year, month);
    $("month").textContent = `${MONTHS[month]} ${year}`;
    $("prev").disabled = key <= today.slice(0, 7);
    $("next").disabled = key >= last.slice(0, 7);
    const cells = [];
    const offset = (new Date(year, month, 1).getDay() + 6) % 7;
    for (let i = 0; i < offset; i += 1) cells.push(document.createElement("span"));
    const total = new Date(year, month + 1, 0).getDate();
    for (let day = 1; day <= total; day += 1) {
      const iso = `${key}-${String(day).padStart(2, "0")}`;
      const button = document.createElement("button");
      button.type = "button";
      button.textContent = day;
      button.dataset.date = iso;
      button.disabled = !available[iso];
      button.setAttribute("aria-label", `${humanDate(iso)}, свободных окон: ${available[iso] || 0}`);
      button.addEventListener("click", () => pickDay(iso, button));
      cells.push(button);
    }
    $("days").replaceChildren(...cells);
  }

  async function loadCalendar() {
    const current = ++version;
    drawCalendar({});
    if (!ready()) { clearSlots("Сначала выберите услугу и врача."); return; }
    clearSlots("Загружаем расписание…");
    try {
      const data = await getJson(form.dataset.calendar, params({ month: monthKey(year, month) }));
      if (current !== version) return;
      const empty = !Object.keys(data.days).length;
      // В конце месяца сразу показываем следующий, если в текущем нет мест.
      if (empty && autoAdvance && monthKey(year, month) < last.slice(0, 7)) {
        autoAdvance = false;
        shift(1);
        return;
      }
      autoAdvance = false;
      drawCalendar(data.days);
      $("slot-hint").textContent = empty ? "В этом месяце свободного времени нет." : "Выберите выделенную дату.";
    } catch (error) {
      if (current === version) $("slot-hint").textContent = error.message;
    }
  }

  async function pickDay(iso, button) {
    $("days").querySelectorAll("button").forEach((b) => b.classList.toggle("selected", b === button));
    clearSlots("Загружаем время…");
    const current = slotVersion;
    try {
      const data = await getJson(form.dataset.slots, params({ date: iso }));
      if (current !== slotVersion) return;
      $("date").value = iso;
      $("slot-title").textContent = `Время на ${humanDate(iso)}`;
      $("slot-hint").textContent = data.slots.length ? "Время указано по часовому поясу клиники." : "Свободного времени не осталось.";
      $("times").replaceChildren(...data.slots.map((slot) => {
        const item = document.createElement("button");
        item.type = "button";
        item.textContent = slot;
        item.setAttribute("aria-pressed", "false");
        item.addEventListener("click", () => {
          $("times").querySelectorAll("button").forEach((b) => {
            b.classList.toggle("selected", b === item);
            b.setAttribute("aria-pressed", String(b === item));
          });
          $("time").value = slot;
          updateSummary();
        });
        return item;
      }));
    } catch (error) {
      if (current === slotVersion) $("slot-hint").textContent = error.message;
    }
  }

  function shift(delta) {
    const date = new Date(year, month + delta, 1);
    year = date.getFullYear();
    month = date.getMonth();
    loadCalendar();
  }

  $("prev").addEventListener("click", () => { autoAdvance = false; shift(-1); });
  $("next").addEventListener("click", () => { autoAdvance = false; shift(1); });
  $("service").addEventListener("change", () => { filterDoctors(); autoAdvance = true; loadCalendar(); });
  form.addEventListener("change", (event) => {
    if (event.target.name === "doctor_id") { autoAdvance = true; loadCalendar(); }
    else updateSummary();
  });

  // Если пришли по ссылке «Записаться к врачу», а услуга ещё не выбрана, врач сохраняется.
  filterDoctors();
  loadCalendar();
})();
