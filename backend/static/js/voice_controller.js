document.addEventListener('DOMContentLoaded', function () {
  const voiceText = document.getElementById('voice-text');

  // Create mic button
  const button = document.createElement('button');
  button.id = 'voiceBtn';
  button.innerHTML = '🎤';
  button.className = 'fixed bottom-6 right-6 bg-blue-600 text-white p-4 rounded-full shadow-lg z-50 hover:bg-blue-700';
  document.body.appendChild(button);

  // Setup speech recognition
  const recognition = new (window.SpeechRecognition || window.webkitSpeechRecognition)();
  recognition.lang = 'en-IN';
  recognition.interimResults = false;
  recognition.maxAlternatives = 1;

  // Show voice message
  function showVoiceText(message) {
    voiceText.textContent = message;
    voiceText.classList.remove('hidden');

    setTimeout(() => {
      voiceText.classList.add('hidden');
    }, 40000);
  }

  // Start listening
  button.addEventListener('click', () => {
    showVoiceText("Listening...");
    recognition.start();
  });

 recognition.onresult = async (event) => {
  const command = event.results[0][0].transcript;
  console.log('Voice command:', command);
  showVoiceText(`Heard: "${command}"`);

  // Get current location first
  if (navigator.geolocation) {
    navigator.geolocation.getCurrentPosition(async (position) => {
      const latitude = position.coords.latitude;
      const longitude = position.coords.longitude;

      const csrfToken = document.querySelector('[name=csrfmiddlewaretoken]')?.value;

      try {
        const response = await fetch('/core/api/voice-command/', {
          method: 'POST',
          headers: {
            'Content-Type': 'application/json',
            'X-CSRFToken': csrfToken || '',
          },
          body: JSON.stringify({
            command,
            latitude,
            longitude
          })
        });

        const data = await response.json();

        if (data.redirect_url) {
          window.location.href = data.redirect_url;
        } else if (data.message) {
          alert(data.message);
        }
      } catch (error) {
        console.error('Error:', error);
        alert('Sorry, something went wrong.');
      }
    }, () => {
      alert("Location access denied.");
    });
  } else {
    alert("Geolocation is not supported by your browser.");
  }
};
});
