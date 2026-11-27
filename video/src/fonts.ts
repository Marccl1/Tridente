import '@fontsource-variable/archivo/wdth.css';
import '@fontsource/jetbrains-mono/400.css';
import '@fontsource/jetbrains-mono/700.css';
import '@fontsource/jetbrains-mono/800.css';
import {continueRender, delayRender} from 'remotion';

// Espera a que las fuentes estén cargadas antes de renderizar cada fotograma
const handle = delayRender('Cargando tipografías');
Promise.all([
  document.fonts.load("900 100px 'Archivo Variable'"),
  document.fonts.load("600 40px 'Archivo Variable'"),
  document.fonts.load("700 40px 'JetBrains Mono'"),
  document.fonts.load("800 40px 'JetBrains Mono'"),
])
  .then(() => continueRender(handle))
  .catch(() => continueRender(handle));
