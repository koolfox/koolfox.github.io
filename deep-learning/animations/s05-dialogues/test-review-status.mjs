import test from 'node:test';
import assert from 'node:assert/strict';
import {showDraftBadge,USER_WAIVED_AUDIO_TIMING_REVIEW} from './review-status.mjs';

test('only an explicit user waiver hides the draft marker',()=>{
 assert.equal(showDraftBadge({caption_alignment:'manually_marked_turn_boundaries'}),true);
 assert.equal(showDraftBadge({caption_alignment:'unreviewed_silence_candidates'}),true);
 assert.equal(showDraftBadge({audio_timing_review_status:USER_WAIVED_AUDIO_TIMING_REVIEW,caption_alignment:'measured_turn_boundaries_clause_timings_proportional_review_required'}),false);
});
