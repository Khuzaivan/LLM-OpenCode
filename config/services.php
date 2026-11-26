<?php

return [

    /*
    |--------------------------------------------------------------------------
    | Third Party Services
    |--------------------------------------------------------------------------
    |
    | Konfigurasi untuk layanan pihak ketiga.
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

    /*
    |--------------------------------------------------------------------------
    | OpenCode
    |--------------------------------------------------------------------------
    |
    | Koneksi Laravel dengan server OpenCode.
    | Provider dan model AI dapat dipilih secara terpisah.
    |
    */

    'opencode' => [
        'url' => env(
            'OPENCODE_API_URL',
            'http://127.0.0.1:4096'
        ),

        'key' => env('OPENCODE_API_KEY', ''),

        'timeout' => (int) env(
            'OPENCODE_TIMEOUT',
            180
        ),

        'prompt_timeout' => (int) env(
            'OPENCODE_PROMPT_TIMEOUT',
            120
        ),
    ],

    /*
    |--------------------------------------------------------------------------
    | OpenRouter
    |--------------------------------------------------------------------------
    |
    | Konfigurasi lama tetap dipertahankan.
    | T-Nose XAI tidak menggunakan provider ini.
    |
    */

    'openrouter' => [
        'key' => env('OPENROUTER_API_KEY', ''),
    ],

    /*
    |--------------------------------------------------------------------------
    | T-Nose XAI - FastAPI
    |--------------------------------------------------------------------------
    |
    | Service Python untuk Random Forest + SHAP.
    | Digunakan untuk memprediksi kategori teh dan
    | menjelaskan kontribusi masing-masing sensor.
    |
    */

    'tnose' => [
        'url' => env(
            'TNOSE_XAI_URL',
            'http://127.0.0.1:5007'
        ),

        'timeout' => (int) env(
            'TNOSE_XAI_TIMEOUT',
            120
        ),
    ],

    /*
    |--------------------------------------------------------------------------
    | T-Nose LLM - OpenCode
    |--------------------------------------------------------------------------
    |
    | Konfigurasi LLM khusus untuk penjelasan hasil XAI.
    |
    | Provider tetap opencode.
    | Model dapat diganti melalui file .env.
    |
    | Default:
    |   Provider : opencode
    |   Model    : big-pickle
    |
    | Model harus tersedia pada provider OpenCode.
    | Pilih model gratis jika ingin menghindari biaya.
    |
    */

    'tnose_llm' => [
        'provider' => env('TNOSE_LLM_PROVIDER', 'opencode'),
        'model' => env('TNOSE_LLM_MODEL', 'big-pickle'),
        'agent' => env('TNOSE_LLM_AGENT', 'build'),
        'allowed_agents' => ['build'],
        'timeout' => (int) env(
            'TNOSE_LLM_TIMEOUT',
            120
        ),
    ],

    /*
    |--------------------------------------------------------------------------
    | Google Gemini - Legacy
    |--------------------------------------------------------------------------
    |
    | Konfigurasi lama dipertahankan agar kode lain
    | yang masih menggunakan Gemini tidak terganggu.
    |
    | Narasi T-Nose nantinya diarahkan ke OpenCode.
    |
    */

    'gemini' => [
        'key' => env('GEMINI_API_KEY', ''),

        'model' => env(
            'GEMINI_MODEL',
            'gemini-3.8-flash'
        ),

        'timeout' => (int) env(
            'GEMINI_TIMEOUT',
            90
        ),
    ],

];
