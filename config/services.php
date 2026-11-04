<?php

return [

    /*
    |--------------------------------------------------------------------------
    | Third Party Services
    |--------------------------------------------------------------------------
    |
    | This file is for storing the credentials for third party services such
    | as Mailgun, Postmark, AWS and more. This file provides the de facto
    | location for this type of information, allowing packages to have
    | a conventional file to locate the various service credentials.
    |
    */

    'postmark' => [
        'key' => env('POSTMARK_API_KEY'),
    ],

    'resend' => [
        'key' => env('RESEND_API_KEY'),
    ],

    'ses' => [
        'key' => env('AWS_ACCESS_KEY_ID'),
        'secret' => env('AWS_SECRET_ACCESS_KEY'),
        'region' => env('AWS_DEFAULT_REGION', 'us-east-1'),
    ],

    'slack' => [
        'notifications' => [
            'bot_user_oauth_token' => env('SLACK_BOT_USER_OAUTH_TOKEN'),
            'channel' => env('SLACK_BOT_USER_DEFAULT_CHANNEL'),
        ],
    ],

    'opencode' => [
        'url' => env('OPENCODE_API_URL', 'http://localhost:9999'),
        'key' => env('OPENCODE_API_KEY', ''),
        'timeout' => (int) env('OPENCODE_TIMEOUT', 180),
        'prompt_timeout' => (int) env('OPENCODE_PROMPT_TIMEOUT', 120),
    ],

    'openrouter' => [
        'key' => env('OPENROUTER_API_KEY', ''),
    ],

    /*
    |--------------------------------------------------------------------------
    | T-Nose XAI (FastAPI)
    |--------------------------------------------------------------------------
    | Service Python untuk model black-box + Explainable AI. Dijalankan lewat
    | scripts\start-tnose.ps1 sebelum membuka halaman /teh.
    */
    'tnose' => [
        'url'     => env('TNOSE_XAI_URL', 'http://127.0.0.1:5007'),
        'timeout' => (int) env('TNOSE_XAI_TIMEOUT', 120),
    ],

    /*
    |--------------------------------------------------------------------------
    | Google Gemini
    |--------------------------------------------------------------------------
    | Dipakai untuk menyusun narasi aroma dari keluaran XAI. Prompt-nya
    | membatasi klaim dan keluarannya divalidasi ulang di sisi server.
    */
    'gemini' => [
        'key'     => env('GEMINI_API_KEY', ''),
        'model'   => env('GEMINI_MODEL', 'gemini-3.8-flash'),
        'timeout' => (int) env('GEMINI_TIMEOUT', 90),
    ],

];
