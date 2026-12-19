// Show the per-person amount boxes only when the split type is "Custom".
var splitType = document.getElementById("split-type");

if (splitType) {
    var customInputs = document.querySelectorAll(".custom-share");

    function updateCustomInputs() {
        var isCustom = splitType.value === "Custom";
        customInputs.forEach(function (input) {
            input.hidden = !isCustom;
            input.required = isCustom && input.closest(".participant").querySelector("input[type=checkbox]").checked;
        });
    }

    splitType.addEventListener("change", updateCustomInputs);
    document.querySelectorAll(".participant input[type=checkbox]").forEach(function (box) {
        box.addEventListener("change", updateCustomInputs);
    });
    updateCustomInputs();
}
