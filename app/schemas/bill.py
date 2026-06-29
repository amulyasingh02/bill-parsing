from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field


class TravelDetails(BaseModel):
    origin: str | None = None
    destination: str | None = None
    travel_date: str | None = None
    vehicle_number: str | None = None
    ticket_number: str | None = None
    pnr_number: str | None = None


class AccommodationDetails(BaseModel):
    hotel_name: str | None = None
    check_in_date: str | None = None
    check_out_date: str | None = None
    room_number: str | None = None
    number_of_nights: str | int | None = None


class FuelDetails(BaseModel):
    fuel_type: str | None = None
    quantity: str | float | None = None
    rate_per_unit: str | float | None = None
    odometer_reading: str | None = None


class BillData(BaseModel):
    model_config = ConfigDict(extra="ignore")

    document_type: str | None = None
    expense_category: str | None = None

    vendor_name: str | None = None
    vendor_gstin: str | None = None
    vendor_pan: str | None = None

    invoice_number: str | None = None
    transaction_id: str | None = None
    reference_number: str | None = None

    invoice_date: str | None = None
    invoice_time: str | None = None

    vendor_address: str | None = None
    vendor_city: str | None = None
    vendor_state: str | None = None
    vendor_pincode: str | None = None
    place_of_supply: str | None = None

    customer_name: str | None = None
    customer_id: str | None = None
    customer_gstin: str | None = None

    payment_method: str | None = None
    payment_reference: str | None = None
    card_last_four_digits: str | None = None

    currency: str | None = None

    subtotal_amount: str | float | None = None
    discount_amount: str | float | None = None
    taxable_amount: str | float | None = None

    cgst_amount: str | float | None = None
    sgst_amount: str | float | None = None
    igst_amount: str | float | None = None
    cess_amount: str | float | None = None

    total_tax_amount: str | float | None = None
    total_amount: str | float | None = None

    travel_details: TravelDetails = Field(default_factory=TravelDetails)
    accommodation_details: AccommodationDetails = Field(
        default_factory=AccommodationDetails
    )
    fuel_details: FuelDetails = Field(default_factory=FuelDetails)

    confidence_notes: list[str] = Field(default_factory=list)
    raw_ocr_summary: str | None = None
