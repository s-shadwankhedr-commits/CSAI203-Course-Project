const expenseForm = document.getElementById("expense-form");

if (expenseForm) {
    const formTitle = document.getElementById("form-title");
    const saveButton = document.getElementById("save-button");
    const cancelButton = document.getElementById("cancel-edit");

    const amountInput = document.getElementById("amount");
    const descriptionInput = document.getElementById("description");
    const categoryInput = document.getElementById("category_id");
    const dateInput = document.getElementById("expense_date");

    document.querySelectorAll(".edit-button").forEach((button) => {
        button.addEventListener("click", () => {
            const expenseId = button.dataset.id;

            expenseForm.action = `/expenses/${expenseId}/update`;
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

    cancelButton.addEventListener("click", resetExpenseForm);

    function resetExpenseForm() {
        expenseForm.reset();
        expenseForm.action = "/expenses/add";
        formTitle.textContent = "Add an expense";
        saveButton.textContent = "Save Expense";
        cancelButton.hidden = true;
    }
}

document.querySelectorAll(".delete-form").forEach((form) => {
    form.addEventListener("submit", (event) => {
        const confirmed = window.confirm("Are you sure you want to delete this expense?");
        if (!confirmed) {
            event.preventDefault();
        }
    });
});
