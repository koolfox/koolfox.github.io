// One worker per export. Navigation releases the synthesizer and its audio buffers.
import ESpeakNG from './course-voice-runtime/espeak-ng.js';

self.onmessage = async ({data: captions}) => {
  try {
    const response = await fetch(new URL('./course-voice-runtime/espeak-ng.wasm', import.meta.url));
    if (!response.ok) throw new Error('Missing voice runtime');
    const binary = await response.arrayBuffer();
    for (const caption of captions) {
      const runtime = await ESpeakNG({
        wasmBinary: binary,
        arguments: ['-v', 'fa', '-s', '155', '-w', 'page.wav', '--', caption],
      });
      const wave = runtime.FS.readFile('page.wav').buffer;
      self.postMessage({wave}, [wave]);
    }
    self.postMessage({done: true});
  } catch (error) {
    self.postMessage({error: String(error)});
  }
};
