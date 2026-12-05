// Expense form elements
var expenseForm = document.getElementById("expense-form");

if (expenseForm) {
    var formTitle = document.getElementById("form-title");
    var saveButton = document.getElementById("save-button");
    var cancelButton = document.getElementById("cancel-edit");

    var amountInput = document.getElementById("amount");
    var descriptionInput = document.getElementById("description");
    var categoryInput = document.getElementById("category_id");
    var dateInput = document.getElementById("expense_date");

    // Edit button
    document.querySelectorAll(".edit-button").forEach(function (button) {
        button.addEventListener("click", function () {
            var expenseId = button.dataset.id;

            expenseForm.action = "/expenses/" + expenseId + "/update";
            amountInput.value = button.dataset.amount;
            descriptionInput.value = button.dataset.description;
            categoryInput.value = button.dataset.category;
            dateInput.value = button.dataset.date;

            formTitle.textContent = "Edit expense";
            saveButton.textContent = "Save Changes";
            cancelButton.hidden = false;

            expenseForm.scrollIntoView({ behavior: "smooth", block: "start" });
        });
    });

    // Cancel edit
    cancelButton.addEventListener("click", resetExpenseForm);

    // resetExpenseForm
    function resetExpenseForm() {
        expenseForm.reset();
        expenseForm.action = "/expenses/add";
        formTitle.textContent = "Add an expense";
        saveButton.textContent = "Save Expense";
        cancelButton.hidden = true;
    }
}

// Delete confirmation
document.querySelectorAll(".delete-form").forEach(function (form) {
    form.addEventListener("submit", function (event) {
        var confirmed = window.confirm("Are you sure you want to delete this expense?");

        if (!confirmed) {
            event.preventDefault();
        }
    });
});
