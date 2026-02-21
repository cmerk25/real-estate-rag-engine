-- Add amenities and additional_info text columns for simplified frontend access
-- These complement the existing normalized amenity relationships

-- Add amenities as a text column (comma-separated for easy display)
ALTER TABLE properties
ADD COLUMN IF NOT EXISTS amenities TEXT;

-- Add additional_info column for extra property details
ALTER TABLE properties
ADD COLUMN IF NOT EXISTS additional_info TEXT;

-- Optionally populate amenities column from the relationship (run this after adding the column)
-- This would need to be done via Python script to join the data
