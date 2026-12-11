export interface DietaryDashboardSummary {
  service_date: string;
  active_diet_orders: number;
  npo_orders: number;
  therapeutic_orders: number;
  meals_allocated: number;
  meals_dispatched: number;
  meals_delivered: number;
  meals_exceptions: number;
  batches_preparing: number;
  batches_ready: number;
  batches_rejected: number;
}

export interface DietCategory {
  id: string;
  code: string;
  name: string;
  is_npo: boolean;
  is_therapeutic: boolean;
}

export interface PatientDietaryProfile {
  id: string;
  patient: string;
  patient_uhid: string;
  patient_name: string;
  ward_label: string;
  bed_label: string;
  preferred_category_name: string;
  food_allergies: string[];
  food_intolerances: string[];
  medical_restrictions: string;
}

export interface DietOrder {
  id: string;
  order_number: string;
  patient: string;
  patient_uhid: string;
  patient_name: string;
  ward_label: string;
  bed_label: string;
  diet_category: string;
  diet_category_code: string;
  diet_category_name: string;
  is_npo: boolean;
  priority: string;
  effective_date: string;
  status: string;
  meal_instructions: string;
}

export interface MealSchedule {
  id: string;
  schedule_code: string;
  service_date: string;
  meal_slot: string;
  preparation_deadline: string;
  status: string;
}

export interface MenuItem {
  id: string;
  code: string;
  name: string;
  meal_slot: string;
  diet_category_codes: string[];
  allergen_tags: string[];
  portion_size: string;
  calories_kcal: number;
  protein_grams: string;
  is_available: boolean;
}

export interface KitchenBatch {
  id: string;
  batch_number: string;
  meal_schedule: string;
  service_date: string;
  meal_slot: string;
  menu_item: string;
  menu_item_name: string;
  diet_category_name: string;
  quantity_required: number;
  quantity_prepared: number;
  status: string;
}

export interface FoodQualityInspection {
  id: string;
  inspection_number: string;
  batch: string;
  batch_number: string;
  temperature_celsius: string | null;
  hygiene_ok: boolean;
  result: string;
  rejection_reason: string;
  inspected_at: string;
}

export interface MealAllocation {
  id: string;
  tray_number: string;
  patient_uhid: string;
  patient_name: string;
  menu_item_name: string;
  diet_category_name: string;
  service_date: string;
  meal_slot: string;
  ward_label: string;
  bed_label: string;
  status: string;
  delivery_confirmed_by_name: string;
}

export interface FoodWastageRecord {
  id: string;
  wastage_number: string;
  menu_item_name: string;
  ward_label: string;
  quantity_wasted: string;
  unit: string;
  reason: string;
}
