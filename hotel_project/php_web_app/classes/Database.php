<?php
/**
 * classes/Database.php
 * ====================
 * One shared PDO connection to MySQL (the "singleton" pattern):
 * the first call to Database::get() connects, later calls reuse it.
 *
 * PDO is used with PREPARED STATEMENTS everywhere in the project, which
 * protects every query against SQL injection.
 */
class Database
{
    private static ?PDO $connection = null;

    public static function get(): PDO
    {
        if (self::$connection === null) {
            try {
                self::$connection = new PDO(
                    'mysql:host=' . DB_HOST . ';dbname=' . DB_NAME . ';charset=utf8mb4',
                    DB_USER,
                    DB_PASS,
                    [
                        PDO::ATTR_ERRMODE            => PDO::ERRMODE_EXCEPTION, // errors become exceptions
                        PDO::ATTR_DEFAULT_FETCH_MODE => PDO::FETCH_ASSOC,       // rows as ['column' => value]
                        PDO::ATTR_EMULATE_PREPARES   => false,                  // real prepared statements
                    ]
                );
            } catch (PDOException $e) {
                // Never show raw database errors (they can leak passwords/paths).
                http_response_code(500);
                exit('Cannot connect to the database. Start MySQL in XAMPP and import database/hotel_db.sql.');
            }
        }
        return self::$connection;
    }

    /** Shortcut: run a prepared query and return the statement. */
    public static function run(string $sql, array $params = []): PDOStatement
    {
        $statement = self::get()->prepare($sql);
        $statement->execute($params);
        return $statement;
    }
}
