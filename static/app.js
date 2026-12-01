document.addEventListener("DOMContentLoaded", function () {
  const navLinks = document.querySelectorAll(".nav-links a");
  const navigation = document.querySelector(".nav-links");

  navLinks.forEach(function (link) {
    link.addEventListener("click", function () {
      if (navigation) {
        navigation.classList.remove("open");
      }
    });
  });
});