document.addEventListener("DOMContentLoaded", () => {
  // Mobile navbar toggle
  const hamburger = document.getElementById("hamburgerBtn");
  const navLinks = document.getElementById("navLinks");
  if (hamburger && navLinks) {
    hamburger.addEventListener("click", () => {
      navLinks.classList.toggle("open");
    });
  }

  // Dismiss flash alerts
  document.querySelectorAll(".alert-close").forEach((btn) => {
    btn.addEventListener("click", () => {
      btn.closest(".alert").remove();
    });
  });

  // Save / Bookmark Scholarship AJAX handler
  document.querySelectorAll(".save-btn").forEach((btn) => {
    btn.addEventListener("click", async () => {
      const schId = btn.dataset.id;
      try {
        const res = await fetch(`/api/save/${schId}`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
        });
        if (res.status === 401) {
          showToast("Please log in to save favorite scholarships.");
          setTimeout(() => {
            window.location.href = "/login";
          }, 1100);
          return;
        }
        const data = await res.json();
        if (data.ok) {
          btn.classList.toggle("saved", data.saved);
          const icon = btn.querySelector("i");
          if (icon) {
            icon.className = data.saved ? "fa-solid fa-heart" : "fa-regular fa-heart";
          }
          showToast(data.saved ? "Scholarship saved to your dashboard!" : "Removed from saved scholarships.");
        } else {
          showToast(data.error || "Could not update saved state.");
        }
      } catch (err) {
        showToast("Network error while saving scholarship.");
      }
    });
  });
});

function showToast(message) {
  let toast = document.getElementById("scToast");
  if (!toast) {
    toast = document.createElement("div");
    toast.id = "scToast";
    toast.className = "toast";
    document.body.appendChild(toast);
  }
  toast.textContent = message;
  toast.classList.add("show");
  setTimeout(() => {
    toast.classList.remove("show");
  }, 2600);
}
