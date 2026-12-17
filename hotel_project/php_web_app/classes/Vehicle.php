<?php
/**
 * classes/Vehicle.php
 * ===================
 * Trip pricing for each vehicle type - same rules as models/vehicles.py.
 *
 *     Vehicle (abstract)
 *       |-- SaloonCar      per km, 50 km minimum
 *       |-- TourVan        per km + guide 3,500/day + park fee 1,500/person/day
 *       |-- ShuttleBus     per km + driver allowance 5,000/day
 *       |-- UtilityPickup  internal stock runs only (return trip fuel)
 */

// =============================================================================
// SECTION 1: ABSTRACT BASE CLASS + FACTORY
// =============================================================================
abstract class Vehicle
{
    public function __construct(protected array $row)
    {
    }

    public static function fromRow(array $row): Vehicle
    {
        return match ($row['type']) {
            'saloon'      => new SaloonCar($row),
            'tour_van'    => new TourVan($row),
            'shuttle_bus' => new ShuttleBus($row),
            'utility'     => new UtilityPickup($row),
            default       => throw new InvalidArgumentException('Unknown vehicle type ' . $row['type']),
        };
    }

    public function ratePerKm(): float
    {
        return (float) $this->row['rate_per_km'];
    }

    /** Can this vehicle take guests on excursions? (Pickup overrides to false.) */
    public function carriesGuests(): bool
    {
        return true;
    }

    abstract public function calculateTripCost(float $km, int $days = 1, int $passengers = 1): float;
}

// =============================================================================
// SECTION 2: VEHICLE TYPES
// =============================================================================
class SaloonCar extends Vehicle
{
    public function calculateTripCost(float $km, int $days = 1, int $passengers = 1): float
    {
        return round(max($km, 50) * $this->ratePerKm(), 2);
    }
}

class TourVan extends Vehicle
{
    const GUIDE_FEE_PER_DAY = 3500;
    const PARK_FEE_PER_PERSON = 1500;

    public function calculateTripCost(float $km, int $days = 1, int $passengers = 1): float
    {
        return round($km * $this->ratePerKm()
            + self::GUIDE_FEE_PER_DAY * $days
            + self::PARK_FEE_PER_PERSON * $passengers * $days, 2);
    }
}

class ShuttleBus extends Vehicle
{
    const DRIVER_ALLOWANCE_PER_DAY = 5000;

    public function calculateTripCost(float $km, int $days = 1, int $passengers = 1): float
    {
        return round($km * $this->ratePerKm() + self::DRIVER_ALLOWANCE_PER_DAY * $days, 2);
    }
}

class UtilityPickup extends Vehicle
{
    public function carriesGuests(): bool
    {
        return false;
    }

    public function calculateTripCost(float $km, int $days = 1, int $passengers = 1): float
    {
        return round($km * 2 * $this->ratePerKm(), 2);   // there and back
    }
}
