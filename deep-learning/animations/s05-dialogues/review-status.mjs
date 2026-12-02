/** A user waiver is distinct from a manually reviewed audio or subtitle. */
export const USER_WAIVED_AUDIO_TIMING_REVIEW='user_waived_audio_timing_review';
export function showDraftBadge(timeline) {
  return timeline?.audio_timing_review_status !== USER_WAIVED_AUDIO_TIMING_REVIEW;
}
