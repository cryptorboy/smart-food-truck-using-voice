function startVoiceSearch() {
    const recognition = new (window.SpeechRecognition || window.webkitSpeechRecognition)();
    recognition.lang = 'en-IN';
    recognition.interimResults = false;
    recognition.maxAlternatives = 1;

    recognition.start();

    recognition.onresult = function(event) {
        const transcript = event.results[0][0].transcript;

        // Show what was said
        const saidEl = document.getElementById("voice-said");
        if (saidEl) {
            saidEl.innerText = "🎙️ You said: " + transcript;
            saidEl.classList.remove("hidden");
        }

        // Send to OpenAI
        fetch('/api/voice-location/', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
                'X-CSRFToken': getCSRFToken()
            },
            body: JSON.stringify({ transcript: transcript })
        })
        .then(response => response.json())
        .then(data => {
            if (data.location) {
                document.getElementById("location_name").value = data.location;

                const feedback = document.getElementById("voice-feedback");
                if (feedback) {
                    feedback.innerText = "📍 Interpreted Location: " + data.location;
                    feedback.classList.remove("hidden");
                }

                // ✅ Automatically submit the form
                document.getElementById("location-form").submit();
            } else {
                document.getElementById("voice-feedback").innerText = "❌ Could not extract location.";
            }
        })
        .catch(err => {
            console.error("Voice API error:", err);
        });
    };
}

function getCSRFToken() {
    const name = 'csrftoken';
    const cookies = document.cookie.split(';');
    for (let i = 0; i < cookies.length; i++) {
        const c = cookies[i].trim();
        if (c.startsWith(name + '=')) {
            return decodeURIComponent(c.slice(name.length + 1));
        }
    }
    return '';
}


