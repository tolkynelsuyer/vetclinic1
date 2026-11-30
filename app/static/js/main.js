"use strict";
document.documentElement.classList.add("js");

const burger = document.querySelector(".burger");
burger?.addEventListener("click", () => {
  const open = document.getElementById("nav").classList.toggle("open");
  burger.setAttribute("aria-expanded", String(open));
});

document.querySelectorAll(".flash button").forEach((button) =>
  button.addEventListener("click", () => button.parentElement.remove()));

// Подтверждение необратимых действий
document.addEventListener("submit", (event) => {
  const message = event.target.dataset.confirm;
  if (message && !window.confirm(message)) event.preventDefault();
});

// Фильтр услуг по категориям
const chips = document.querySelectorAll("[data-filter]");
chips.forEach((chip) => chip.addEventListener("click", () => {
  chips.forEach((item) => {
    item.classList.toggle("active", item === chip);
    item.setAttribute("aria-pressed", String(item === chip));
  });
  document.querySelectorAll("[data-category]").forEach((card) => {
    card.hidden = Boolean(chip.dataset.filter) && card.dataset.category !== chip.dataset.filter;
  });
}));

// Заполнение формы демо-аккаунтом
document.querySelectorAll("[data-email]").forEach((button) => button.addEventListener("click", () => {
  document.getElementById("login-email").value = button.dataset.email;
  document.getElementById("login-password").value = button.dataset.password;
}));

// На телефоне прокручиваем меню кабинета к активному разделу
const activeLink = document.querySelector(".sidebar nav a.active");
if (activeLink) {
  const menu = activeLink.parentElement;
  menu.scrollLeft = activeLink.offsetLeft - menu.offsetLeft - 12;
}
