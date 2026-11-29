const sound = document.querySelector('.sound');
if ('speechSynthesis' in window) {
  sound.addEventListener('click', () => {
    const say = new SpeechSynthesisUtterance([...document.querySelectorAll('h1, .hello p, .steps li, .stop')].map(e => e.textContent.trim().replace(/[.!]?$/, '.')).join(' '));
    say.lang = 'id-ID';
    say.rate = .9;
    speechSynthesis.cancel();
    speechSynthesis.speak(say);
  });
} else {
  sound.hidden = true;
}
