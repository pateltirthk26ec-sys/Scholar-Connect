const TRANSLATIONS = {
  en: {
    nav_home: "Home",
    nav_find: "Find Scholarships",
    nav_how: "How It Works",
    nav_about: "About Us",
    nav_login: "Login",
    nav_dashboard: "Dashboard",
    nav_admin: "Admin",
    nav_logout: "Logout",
    hero_title: "Your Future Deserves Every Opportunity.",
    hero_subtitle: "Discover scholarships that match your dreams, education and financial needs.",
    hero_cta_search: "Search Scholarships",
    hero_cta_eligibility: "Check My Eligibility",
    how_title: "How ScholarConnect Works",
    how_subtitle: "Three simple steps built especially for first-year college and rural students.",
    featured_title: "Featured Scholarships",
    featured_subtitle: "Explore high-impact demonstration scholarships across India.",
    elig_title: "Scholarship Eligibility Finder",
    elig_subtitle: "Fill in your personal, financial, and academic details to unlock exact matches.",
    btn_next: "Next Step",
    btn_prev: "Previous",
    btn_submit_match: "Find Scholarships",
    results_title: "Scholarship Discovery",
    dash_title: "Student Dashboard",
    demo_banner_text: "Demonstration Platform: Sample scholarships, deadlines, and links are for educational demonstration only."
  },
  gu: {
    nav_home: "હોમ",
    nav_find: "શિષ્યવૃત્તિ શોધો",
    nav_how: "કેવી રીતે કાર્ય કરે છે",
    nav_about: "અમારા વિશે",
    nav_login: "લૉગિન",
    nav_dashboard: "ડેશબોર્ડ",
    nav_admin: "એડમિન",
    nav_logout: "લૉગઆઉટ",
    hero_title: "તમારું ભવિષ્ય દરેક તકને લાયક છે.",
    hero_subtitle: "તમારા સપના, શિક્ષણ અને આર્થિક જરૂરિયાતોને અનુરૂપ શિષ્યવૃત્તિ શોધો.",
    hero_cta_search: "શિષ્યવૃત્તિ શોધો",
    hero_cta_eligibility: "મારી પાત્રતા તપાસો",
    how_title: "ScholarConnect કેવી રીતે કામ કરે છે",
    how_subtitle: "પ્રથમ વર્ષના કોલેજ અને ગ્રામીણ વિદ્યાર્થીઓ માટે ખાસ ત્રણ સરળ પગલાં.",
    featured_title: "મુખ્ય શિષ્યવૃત્તિઓ",
    featured_subtitle: "સમગ્ર ભારતની મુખ્ય ડેમો શિષ્યવૃત્તિઓ જુઓ.",
    elig_title: "શિષ્યવૃત્તિ પાત્રતા ફોર્મ",
    elig_subtitle: "સચોટ શિષ્યવૃત્તિ મેળવવા માટે તમારી વ્યક્તિગત, આવક અને શૈક્ષણિક વિગતો ભરો.",
    btn_next: "આગળનું પગલું",
    btn_prev: "પાછળ",
    btn_submit_match: "શિષ્યવૃત્તિ શોધો",
    results_title: "શિષ્યવૃત્તિ પરિણામો",
    dash_title: "વિદ્યાર્થી ડેશબોર્ડ",
    demo_banner_text: "ડેમો પ્લેટફોર્મ: અહીં દર્શાવેલ શિષ્યવૃત્તિઓ, અંતિમ તારીખો અને લિંક્સ માત્ર શૈક્ષણિક પ્રદર્શન માટે છે."
  }
};

function applyLanguage(lang) {
  const dict = TRANSLATIONS[lang] || TRANSLATIONS.en;
  document.querySelectorAll("[data-i18n]").forEach((el) => {
    const key = el.dataset.i18n;
    if (dict[key]) {
      el.textContent = dict[key];
    }
  });

  document.querySelectorAll(".lang-btn").forEach((btn) => {
    btn.classList.toggle("active", btn.dataset.lang === lang);
  });

  localStorage.setItem("scholarconnect_lang", lang);
}

document.addEventListener("DOMContentLoaded", () => {
  const savedLang = localStorage.getItem("scholarconnect_lang") || "en";
  applyLanguage(savedLang);

  document.querySelectorAll(".lang-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      applyLanguage(btn.dataset.lang);
    });
  });
});
