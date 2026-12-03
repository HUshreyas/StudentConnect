// StudentConnect - minimal JS
document.addEventListener('DOMContentLoaded', function () {
  document.querySelectorAll('.flash-container .alert').forEach(function (el) {
    setTimeout(function () {
      if (typeof bootstrap !== 'undefined') {
        var alert = bootstrap.Alert.getOrCreateInstance(el);
        if (alert) alert.close();
      }
    }, 5000);
  });

  var addSemester = document.getElementById('addSemester');
  if (addSemester) {
    addSemester.addEventListener('click', function () {
      var container = document.getElementById('semesterRows');
      var row = document.createElement('div');
      row.className = 'row g-2 mb-2 semester-row';
      row.innerHTML =
        '<div class="col-md-5"><input type="number" step="0.01" min="0" max="10" name="sgpa" class="form-control" placeholder="SGPA" required></div>' +
        '<div class="col-md-5"><input type="number" min="1" name="credits" class="form-control" placeholder="Credits" required></div>' +
        '<div class="col-md-2"><button type="button" class="btn btn-outline-danger btn-sm remove-row">×</button></div>';
      container.appendChild(row);
      row.querySelector('.remove-row').addEventListener('click', function () {
        if (container.querySelectorAll('.semester-row').length > 1) row.remove();
      });
    });
    document.querySelectorAll('.remove-row').forEach(function (btn) {
      btn.addEventListener('click', function () {
        if (document.querySelectorAll('.semester-row').length > 1) {
          btn.closest('.semester-row').remove();
        }
      });
    });
  }
});
