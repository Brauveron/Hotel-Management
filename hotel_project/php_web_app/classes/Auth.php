<?php
/**
 * classes/Auth.php
 * ================
 * Login, logout and "who is logged in".
 * Passwords are checked with password_verify() against the bcrypt hash in
 * the `users` table; the plain password is never stored anywhere.
 */
class Auth
{
    /** Try to log in. Returns true on success. */
    public static function attempt(string $username, string $password): bool
    {
        $user = Database::run(
            'SELECT id, username, password_hash, full_name, role FROM users WHERE username = ?',
            [strtolower(trim($username))]
        )->fetch();

        if (!$user || !password_verify($password, $user['password_hash'])) {
            return false;   // same answer for "no user" and "wrong password"
        }

        session_regenerate_id(true);    // new session id after login (stops session fixation)
        unset($user['password_hash']);  // never keep the hash in the session
        $_SESSION['user'] = $user;
        return true;
    }

    /** The logged-in user as an array, or null. */
    public static function user(): ?array
    {
        return $_SESSION['user'] ?? null;
    }

    public static function isManager(): bool
    {
        return (self::user()['role'] ?? '') === 'manager';
    }

    public static function logout(): void
    {
        $_SESSION = [];
        session_destroy();
    }
}
