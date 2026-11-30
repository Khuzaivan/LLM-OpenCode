<?php

use App\Http\Controllers\ChatController;
use App\Http\Controllers\ApiDashboardController;
use App\Http\Controllers\OpenCodeController;
use App\Http\Controllers\TnoseController;
use Illuminate\Support\Facades\Route;

Route::get('/', [ChatController::class, 'index']);

Route::post('/chat/send', [ChatController::class, 'sendMessage'])
	->name('chat.send');

// // Route::get('/opencode', [OpenCodeController::class, 'index'])
// // 	->name('opencode.index');

// Route::post('/session', [OpenCodeController::class, 'createSession'])
// 	->name('opencode.session.create');

// Route::post('/session/{sessionId}/message', [OpenCodeController::class, 'sendMessage'])
// 	->name('opencode.message');

// Route::get('/session/{sessionId}/messages', [OpenCodeController::class, 'messages'])
// 	->name('opencode.messages');

// Route::delete('/session/{sessionId}', [OpenCodeController::class, 'deleteSession'])
// 	->name('opencode.session.delete');

Route::get('/api-dashboard', [ApiDashboardController::class, 'index'])
	->name('api.dashboard');

Route::post('/api-dashboard/call', [ApiDashboardController::class, 'call'])
	->name('api.dashboard.call');
/*
|--------------------------------------------------------------------------
| T-Nose XAI - aroma teh hijau
|--------------------------------------------------------------------------
*/
Route::get('/teh', [TnoseController::class, 'index'])
	->name('teh.index');

Route::post('/teh/analyze', [TnoseController::class, 'analyze'])
	->name('teh.analyze');

Route::post('/teh/evaluate', [TnoseController::class, 'evaluate'])
	->name('teh.evaluate');


// BEGIN AROMA PROFILE INTEGRATION V1

Route::get(
    '/teh/profil-aroma',
    [\App\Http\Controllers\AromaProfileController::class, 'index']
)->name('teh.aroma-profile');

Route::get(
    '/teh/profil-aroma/codes',
    [\App\Http\Controllers\AromaProfileController::class, 'codes']
)->name('teh.aroma.codes');

Route::get(
    '/teh/profil-aroma/profile',
    [\App\Http\Controllers\AromaProfileController::class, 'profile']
)->name('teh.aroma.profile');

// END AROMA PROFILE INTEGRATION V1


// STEP 11E - Penjelasan profil aroma menggunakan OpenCode AI
Route::post(
    '/teh/profil-aroma/narrative',
    [\App\Http\Controllers\AromaProfileController::class, 'narrative']
)->name('teh.aroma.narrative');