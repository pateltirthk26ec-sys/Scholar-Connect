document.addEventListener("DOMContentLoaded", () => {
  const form = document.getElementById("eligibilityForm");
  if (!form) return;

  const steps = Array.from(form.querySelectorAll(".form-step"));
  const indicators = Array.from(document.querySelectorAll(".step-indicator"));
  let currentStep = 0;

  function showStep(index) {
    steps.forEach((step, idx) => {
      step.classList.toggle("active", idx === index);
    });
    indicators.forEach((ind, idx) => {
      ind.classList.toggle("active", idx === index);
      ind.classList.toggle("completed", idx < index);
    });
    currentStep = index;
    window.scrollTo({ top: 120, behavior: "smooth" });
  }

  function validateStep(index) {
    const stepEl = steps[index];
    const requiredFields = stepEl.querySelectorAll("[required]");
    let valid = true;

    requiredFields.forEach((field) => {
      const errorEl = field.parentElement.querySelector(".field-error");
      let fieldValid = field.value.trim() !== "";

      if (fieldValid && field.type === "number") {
        const num = parseFloat(field.value);
        if (isNaN(num)) fieldValid = false;
        if (field.min !== "" && num < parseFloat(field.min)) fieldValid = false;
        if (field.max !== "" && num > parseFloat(field.max)) fieldValid = false;
      }

      if (field.id === "score_value" && fieldValid) {
        const scoreType = document.getElementById("score_type")?.value;
        const val = parseFloat(field.value);
        if (scoreType === "CGPA" && (val < 0 || val > 10)) fieldValid = false;
        if (scoreType === "Percentage" && (val < 0 || val > 100)) fieldValid = false;
      }

      field.classList.toggle("is-invalid", !fieldValid);
      if (errorEl) {
        errorEl.style.display = fieldValid ? "none" : "block";
      }
      if (!fieldValid) valid = false;
    });

    return valid;
  }

  form.querySelectorAll(".next-step-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      if (validateStep(currentStep) && currentStep < steps.length - 1) {
        showStep(currentStep + 1);
      }
    });
  });

  form.querySelectorAll(".prev-step-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      if (currentStep > 0) {
        showStep(currentStep - 1);
      }
    });
  });

  form.addEventListener("submit", (e) => {
    if (!validateStep(currentStep)) {
      e.preventDefault();
    }
  });

  // Update score max hint dynamically
  const scoreTypeSelect = document.getElementById("score_type");
  const scoreInput = document.getElementById("score_value");
  if (scoreTypeSelect && scoreInput) {
    const syncScoreLimit = () => {
      if (scoreTypeSelect.value === "CGPA") {
        scoreInput.max = "10";
        scoreInput.placeholder = "e.g. 8.4 (out of 10)";
      } else {
        scoreInput.max = "100";
        scoreInput.placeholder = "e.g. 82.5 (out of 100)";
      }
    };
    scoreTypeSelect.addEventListener("change", syncScoreLimit);
    syncScoreLimit();
  }
});
