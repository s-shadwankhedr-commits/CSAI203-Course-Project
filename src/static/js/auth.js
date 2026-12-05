// show / hide password buttons
document.querySelectorAll(".toggle-password").forEach(function (btn) {
    btn.addEventListener("click", function () {
        var input = document.getElementById(btn.dataset.target);
        var hidden = input.type === "password";
        input.type = hidden ? "text" : "password";
        btn.textContent = hidden ? "Hide" : "Show";
    });
});

// quick check on the register form before it is sent.
// The server checks everything again, this is just so the user gets feedback faster.
var registerForm = document.getElementById("register-form");
if (registerForm) {
    registerForm.addEventListener("submit", function (event) {
        var password = document.getElementById("password").value;
        if (password.length < 8) {
            event.preventDefault();
            alert("Password must be at least 8 characters.");
        }
    });
}