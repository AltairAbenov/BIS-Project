/* Profile pages (owner: Yeleussizova Zhannur, week 14): the chosen photo is uploaded at once. */
document.addEventListener("DOMContentLoaded", () => {
  document.querySelectorAll("input[data-autosubmit]").forEach((input) => {
    input.addEventListener("change", () => { if (input.files.length) input.form.submit(); });
  });
});
