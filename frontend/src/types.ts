export type Product = { id:number; category_id:number|null; name:string; slug:string; description:string; price_npr:number; stock:number; image_url:string|null; is_active:boolean }
export type User = { id:number; email:string; full_name:string; phone:string|null; role:string }
export type Order = {
  version:number; created_at:string; updated_at:string|null; dispatched_at:string|null; received_at:string|null
  request_status:string|null; decision:string|null; disputed:boolean
  delivery_pending:boolean; id:number; order_number:string; status:string; payment_method:string; payment_status:string; subtotal_npr:number; delivery_fee_npr:number; total_npr:number; delivery_address:string; customer_phone:string; items:{product_id:number;product_name:string;unit_price_npr:number;quantity:number;line_total_npr:number}[] }
export type Category = { id: number; name: string; slug: string }
