/** Keep the final slide visible through the actual end of narration. */
export function videoEncodingArgs(concat, audio, video, narrationSeconds) {
  if (!Number.isFinite(narrationSeconds) || narrationSeconds <= 0) {
    throw new Error('Invalid narration duration');
  }
  const fps = 12;
  // Round up to a whole frame; narration is never slowed or extended.
  const outputSeconds = Math.ceil(narrationSeconds * fps) / fps;
  return ['-y', '-hide_banner', '-loglevel', 'error', '-f', 'concat', '-safe', '0',
    '-i', concat, '-i', audio, '-vf', `fps=${fps},tpad=stop_mode=clone:stop_duration=1`,
    '-c:v', 'libx264', '-preset', 'fast', '-pix_fmt', 'yuv420p', '-c:a', 'aac',
    '-b:a', '128k', '-t', String(outputSeconds), '-movflags', '+faststart', video];
}
