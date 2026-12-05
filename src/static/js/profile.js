// make sure the two new password fields match before sending the form
var passwordForm = document.getElementById("password-form");
if (passwordForm) {
    passwordForm.addEventListener("submit", function (event) {
        var newPassword = document.getElementById("new_password").value;
        var confirmPassword = document.getElementById("confirm_password").value;
        if (newPassword !== confirmPassword) {
            event.preventDefault();
            alert("New password and confirmation do not match.");
        }
    });
}