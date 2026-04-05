/**
 * SAKALA Hub — Enrollment Page Scripts
 * Handles webcam photo capture and form validation.
 * No external dependencies. Works offline.
 */

(function () {
    "use strict";

    var video = document.getElementById("webcam");
    var canvas = document.getElementById("photoCanvas");
    var preview = document.getElementById("photoPreview");
    var photoData = document.getElementById("photo_data");
    var startBtn = document.getElementById("startCamera");
    var captureBtn = document.getElementById("captureBtn");
    var retakeBtn = document.getElementById("retakeBtn");

    var stream = null;

    // Start camera
    startBtn.addEventListener("click", function () {
        if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
            alert("Camera not available on this device. You can still enroll without a photo.");
            return;
        }
        navigator.mediaDevices.getUserMedia({
            video: { width: 320, height: 240, facingMode: "user" }
        }).then(function (s) {
            stream = s;
            video.srcObject = stream;
            video.style.display = "block";
            startBtn.style.display = "none";
            captureBtn.style.display = "inline-block";
        }).catch(function (err) {
            alert("Could not access camera: " + err.message);
        });
    });

    // Capture photo
    captureBtn.addEventListener("click", function () {
        canvas.width = 320;
        canvas.height = 240;
        var ctx = canvas.getContext("2d");
        ctx.drawImage(video, 0, 0, 320, 240);

        var dataUrl = canvas.toDataURL("image/jpeg", 0.85);
        photoData.value = dataUrl;

        // Show preview, hide video
        preview.src = dataUrl;
        preview.style.display = "block";
        video.style.display = "none";
        captureBtn.style.display = "none";
        retakeBtn.style.display = "inline-block";

        // Stop camera to save battery
        if (stream) {
            stream.getTracks().forEach(function (t) { t.stop(); });
            stream = null;
        }
    });

    // Retake
    retakeBtn.addEventListener("click", function () {
        preview.style.display = "none";
        retakeBtn.style.display = "none";
        photoData.value = "";
        startBtn.style.display = "inline-block";
        startBtn.click(); // Restart camera immediately
    });

    // Form validation
    var form = document.getElementById("enrollForm");
    if (form) {
        form.addEventListener("submit", function (e) {
            var first = document.getElementById("first_name").value.trim();
            var last = document.getElementById("last_name").value.trim();
            if (!first || !last) {
                e.preventDefault();
                alert("First name and last name are required.");
            }
        });
    }
})();
