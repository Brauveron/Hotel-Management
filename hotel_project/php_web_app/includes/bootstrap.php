<?php
/**
 * includes/bootstrap.php
 * ======================
 * Included at the top of EVERY page. It:
 *   1. loads the settings,
 *   2. auto-loads our classes from /classes when first used,
 *   3. starts a secure session,
 *   4. defines small helper functions used by all pages.
 */

// =============================================================================
// SECTION 1: SETTINGS AND CLASS AUTO-LOADING
// =============================================================================
require_once __DIR__ . '/config.php';

// "new Billing()" or "Space::fromRow()" automatically includes classes/Billing.php etc.
spl_autoload_register(function (string $class): void {
    $file = __DIR__ . '/../classes/' . $class . '.php';
    if (is_file($file)) {
        require_once $file;
    }
});
// Space.php and Vehicle.php each hold a family of classes, so load them up front.
require_once __DIR__ . '/../classes/Space.php';
require_once __DIR__ . '/../classes/Vehicle.php';

// =============================================================================
// SECTION 2: SECURE SESSION
// =============================================================================
session_set_cookie_params(['httponly' => true, 'samesite' => 'Lax']);
session_start();

// =============================================================================
// SECTION 3: OUTPUT HELPERS
// =============================================================================

/** Escape text before printing it in HTML (prevents XSS attacks). */
function e($value): string
{
    return htmlspecialchars((string) $value, ENT_QUOTES, 'UTF-8');
}

/** Format a number as Kenyan shillings, e.g. "KES 12,500.00". */
function money($amount): string
{
    return 'KES ' . number_format((float) $amount, 2);
}

// =============================================================================
// SECTION 4: FLASH MESSAGES (shown once after a redirect)
// =============================================================================
function flash(string $type, string $message): void
{
    $_SESSION['flash'][] = ['type' => $type, 'message' => $message];
}

function take_flashes(): array
{
    $messages = $_SESSION['flash'] ?? [];
    unset($_SESSION['flash']);
    return $messages;
}

function redirect(string $page): void
{
    header('Location: ' . $page);
    exit;
}

// =============================================================================
// SECTION 5: CSRF PROTECTION (every POST form carries a secret token)
// =============================================================================
function csrf_token(): string
{
    if (empty($_SESSION['csrf'])) {
        $_SESSION['csrf'] = bin2hex(random_bytes(32));
    }
    return $_SESSION['csrf'];
}

function csrf_field(): string
{
    return '<input type="hidden" name="csrf" value="' . e(csrf_token()) . '">';
}

/** Stop the request if the form did not come from our own page. */
function verify_csrf(): void
{
    if (!hash_equals(csrf_token(), $_POST['csrf'] ?? '')) {
        http_response_code(400);
        exit('Invalid form submission. Please go back and try again.');
    }
}

// =============================================================================
// SECTION 6: SERVER-SIDE INPUT VALIDATION
// (JavaScript also validates, but users can switch JS off, so PHP re-checks.)
// =============================================================================
function input_text(string $name, string $label): string
{
    $value = trim($_POST[$name] ?? '');
    if ($value === '') {
        throw new InvalidArgumentException("$label is required.");
    }
    return $value;
}

function input_phone(string $name): string
{
    $value = str_replace(' ', '', input_text($name, 'Phone number'));
    if (!preg_match('/^(\+254|0)\d{9}$/', $value)) {
        throw new InvalidArgumentException('Phone number must look like 0712345678 or +254712345678.');
    }
    return $value;
}

function input_int(string $name, string $label, int $min = 1): int
{
    $value = filter_var($_POST[$name] ?? '', FILTER_VALIDATE_INT);
    if ($value === false || $value < $min) {
        throw new InvalidArgumentException("$label must be a whole number of at least $min.");
    }
    return $value;
}

function input_number(string $name, string $label): float
{
    $value = filter_var($_POST[$name] ?? '', FILTER_VALIDATE_FLOAT);
    if ($value === false || $value <= 0) {
        throw new InvalidArgumentException("$label must be a number greater than 0.");
    }
    return $value;
}

// =============================================================================
// SECTION 7: ACCESS CONTROL
// =============================================================================
function require_login(): array
{
    $user = Auth::user();
    if ($user === null) {
        flash('error', 'Please log in first.');
        redirect('index.php');
    }
    return $user;
}

function require_manager(): array
{
    $user = require_login();
    if ($user['role'] !== 'manager') {
        flash('error', 'Only managers can do that.');
        redirect('dashboard.php');
    }
    return $user;
}
