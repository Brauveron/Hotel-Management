<?php
/**
 * classes/Kitchen.php
 * ===================
 * Stock deduction for restaurant orders and buffet meals.
 *
 * KEY IDEA - "all or nothing":
 *   The caller opens a DATABASE TRANSACTION first. deduct() locks the stock
 *   rows (SELECT ... FOR UPDATE), checks EVERY ingredient, and only then
 *   subtracts. If anything is short it throws, the caller rolls back, and
 *   no stock is touched. Two waiters ordering at the same moment also cannot
 *   both take the last portion, because the rows are locked.
 */
class Kitchen
{
    /** Ingredients per person for one buffet meal (same as the Python version). */
    const BUFFET_PORTION = ['Rice' => 0.15, 'Chicken' => 0.20, 'Vegetables' => 0.15, 'Flour' => 0.05];

    // =========================================================================
    // SECTION 1: WORK OUT WHAT AN ORDER NEEDS
    // =========================================================================
    /** @param array $dishes [menu_item_id => quantity]  @return array [stock_item_id => amount] */
    public static function ingredientsFor(array $dishes): array
    {
        $needed = [];
        foreach ($dishes as $menuId => $qty) {
            $rows = Database::run(
                'SELECT stock_item_id, qty_per_plate FROM recipe_items WHERE menu_item_id = ?',
                [$menuId]
            )->fetchAll();
            foreach ($rows as $row) {
                $id = (int) $row['stock_item_id'];
                $needed[$id] = ($needed[$id] ?? 0) + $row['qty_per_plate'] * $qty;
            }
        }
        return $needed;
    }

    /** Ingredients for $heads buffet portions, keyed by stock item id. */
    public static function buffetIngredients(int $heads = 1): array
    {
        $needed = [];
        foreach (self::BUFFET_PORTION as $name => $perHead) {
            $id = Database::run('SELECT id FROM stock_items WHERE name = ?', [$name])->fetchColumn();
            $needed[(int) $id] = $perHead * $heads;
        }
        return $needed;
    }

    // =========================================================================
    // SECTION 2: CHECK EVERYTHING, THEN DEDUCT (call inside a transaction!)
    // =========================================================================
    public static function deduct(array $needed): void
    {
        // Pass 1: lock and check every row.
        foreach ($needed as $stockId => $amount) {
            $item = Database::run(
                'SELECT name, unit, quantity FROM stock_items WHERE id = ? FOR UPDATE',
                [$stockId]
            )->fetch();
            if ($item['quantity'] < $amount) {
                throw new RuntimeException(sprintf(
                    'Not enough %s: need %s %s, only %s left. A manager should re-order.',
                    $item['name'], round($amount, 2), $item['unit'], (float) $item['quantity']
                ));
            }
        }
        // Pass 2: everything is available, so subtract.
        foreach ($needed as $stockId => $amount) {
            Database::run('UPDATE stock_items SET quantity = quantity - ? WHERE id = ?', [$amount, $stockId]);
        }
    }

    /** Stock items at or below their re-order level (for alerts). */
    public static function lowStock(): array
    {
        return Database::run('SELECT * FROM stock_items WHERE quantity <= reorder_level ORDER BY name')->fetchAll();
    }
}
