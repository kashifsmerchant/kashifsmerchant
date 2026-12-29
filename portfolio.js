const times = document.querySelectorAll("[data-hour]");
const outcome = document.querySelector(".decision");
for (const choice of times) {
  choice.addEventListener("click", () => {
    for (const time of times)
      time.setAttribute("aria-pressed", time === choice);
    const approved = choice.dataset.hour === "10";
    outcome.classList.toggle("approved", approved);
    outcome.querySelector("b").textContent = approved ? "Proceed" : "Hold";
    outcome.querySelector("span").textContent = approved
      ? "The time matches. The approval still applies."
      : "The time changed. Ask for a new approval.";
  });
}
