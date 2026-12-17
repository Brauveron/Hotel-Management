<?php
/**
 * classes/Space.php
 * =================
 * Pricing rules for rooms and conference halls - the SAME class design as
 * models/spaces.py in the Python version:
 *
 *     Space (abstract)
 *       |-- StandardRoom     rate x nights
 *       |-- DeluxeRoom       (rate + 1,500 amenity fee) x nights
 *       |-- Suite            nights 3+ are 15% off, then +10% service charge
 *       |-- ConferenceRoom   rate x hours + equipment fees
 *
 * Space::fromRow() reads the `type` column and builds the right subclass, so
 * pages just call $space->calculateCost(...) (polymorphism).
 */

// =============================================================================
// SECTION 1: ABSTRACT BASE CLASS
// =============================================================================
abstract class Space
{
    public function __construct(
        protected array $row      // the database row: id, code, name, base_rate ...
    ) {
    }

    /** Factory: turn a DB row into the correct subclass object. */
    public static function fromRow(array $row): Space
    {
        return match ($row['type']) {
            'standard'   => new StandardRoom($row),
            'deluxe'     => new DeluxeRoom($row),
            'suite'      => new Suite($row),
            'conference' => new ConferenceRoom($row),
            default      => throw new InvalidArgumentException('Unknown space type ' . $row['type']),
        };
    }

    public function rate(): float
    {
        return (float) $this->row['base_rate'];
    }

    /** Every subclass prices differently. */
    abstract public function calculateCost(int $units, array $extras = []): float;

    abstract public function unitLabel(): string;
}

// =============================================================================
// SECTION 2: BEDROOMS (per night)
// =============================================================================
class StandardRoom extends Space
{
    public function calculateCost(int $units, array $extras = []): float
    {
        return round($this->rate() * $units, 2);
    }

    public function unitLabel(): string
    {
        return 'night';
    }
}

class DeluxeRoom extends StandardRoom
{
    const AMENITY_FEE = 1500;

    public function calculateCost(int $units, array $extras = []): float
    {
        return round(($this->rate() + self::AMENITY_FEE) * $units, 2);
    }
}

class Suite extends StandardRoom
{
    const SERVICE_CHARGE = 0.10;
    const LONG_STAY_DISCOUNT = 0.15;

    public function calculateCost(int $units, array $extras = []): float
    {
        $full = min($units, 2);
        $discounted = $units - $full;
        $cost = $this->rate() * $full + $this->rate() * (1 - self::LONG_STAY_DISCOUNT) * $discounted;
        return round($cost * (1 + self::SERVICE_CHARGE), 2);
    }
}

// =============================================================================
// SECTION 3: CONFERENCE HALL (per hour + equipment)
// =============================================================================
class ConferenceRoom extends Space
{
    const EQUIPMENT_FEES = ['projector' => 3000, 'sound system' => 4500, 'video conferencing' => 6000];

    public function calculateCost(int $units, array $extras = []): float
    {
        $cost = $this->rate() * $units;
        foreach ($extras as $item) {
            if (!isset(self::EQUIPMENT_FEES[$item])) {
                throw new InvalidArgumentException("Unknown equipment: $item");
            }
            $cost += self::EQUIPMENT_FEES[$item];
        }
        return round($cost, 2);
    }

    public function unitLabel(): string
    {
        return 'hour';
    }
}
