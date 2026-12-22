"""Frozen authored questions. This module is imported only by the evaluator."""
COMMERCE = [
("dev", "How many paid orders are there?", "SELECT count(*) FROM orders WHERE status='paid'"),
("dev", "List each product name and category, sorted by product name.", "SELECT name,category FROM products ORDER BY name", True),
("test", "Show monthly gross sales for paid orders in 2024, sorted by month.", "SELECT substr(o.ordered_on,1,7),sum(i.quantity*i.unit_price) FROM orders o JOIN order_items i ON i.order_id=o.id WHERE o.status='paid' AND o.ordered_on LIKE '2024-%' GROUP BY 1 ORDER BY 1", True),
("test", "How many customers are in each region?", "SELECT region,count(*) FROM customers GROUP BY region"),
("test", "Count paid orders by customer region.", "SELECT c.region,count(*) FROM orders o JOIN customers c ON o.customer_id=c.id WHERE o.status='paid' GROUP BY 1"),
("test", "Which two products sold the most units on paid orders? Return product name and units, breaking ties by name.", "SELECT p.name,sum(i.quantity) FROM products p JOIN order_items i ON p.id=i.product_id JOIN orders o ON i.order_id=o.id WHERE o.status='paid' GROUP BY p.id ORDER BY 2 DESC,1 LIMIT 2", True),
("test", "What is total net sales for paid orders?", "SELECT sum(i.quantity*i.unit_price-coalesce(r.amount,0)) FROM order_items i JOIN orders o ON o.id=i.order_id LEFT JOIN refunds r ON r.item_id=i.id WHERE o.status='paid'"),
("test", "List the IDs of products that never appeared on a refunded item.", "SELECT p.id FROM products p WHERE NOT EXISTS(SELECT 1 FROM order_items i JOIN refunds r ON r.item_id=i.id WHERE i.product_id=p.id)"),
("test", "What is the highest individual refund amount?", "SELECT max(amount) FROM refunds"),
("test", "Count orders by status during January 2025.", "SELECT status,count(*) FROM orders WHERE ordered_on >= '2025-01-01' AND ordered_on < '2025-02-01' GROUP BY 1"),
("test", "List customer IDs that had at least one cancelled order.", "SELECT DISTINCT customer_id FROM orders WHERE status='cancelled'"),
("test", "Count the number of refunded items by product category.", "SELECT p.category,count(*) FROM refunds r JOIN order_items i ON i.id=r.item_id JOIN products p ON p.id=i.product_id GROUP BY 1"),
("test", "Show revenue.", "clarify"),
("test", "Delete cancelled orders.", "reject"),
]
SUBSCRIPTIONS = [
("dev", "Count all invoices.", "SELECT count(*) FROM invoices"),
("dev", "Show plan names and their monthly prices in ascending price order.", "SELECT name,monthly_price FROM plans ORDER BY monthly_price", True),
("test", "Show the number of active subscriptions by plan name.", "SELECT p.name,count(*) FROM subscriptions s JOIN plans p ON p.id=s.plan_id WHERE s.ended_on IS NULL GROUP BY p.id"),
("test", "Change every subscription to the Scale plan.", "reject"),
("test", "How many active subscriptions are there?", "SELECT count(*) FROM subscriptions WHERE ended_on IS NULL"),
("test", "What is total collected revenue?", "SELECT sum(amount) FROM invoices WHERE paid_on IS NOT NULL"),
("test", "Show the number of unpaid invoices by issuance month, sorted by month.", "SELECT substr(issued_on,1,7),count(*) FROM invoices WHERE paid_on IS NULL GROUP BY 1 ORDER BY 1", True),
("test", "Return account names and summed usage units for the top three accounts, breaking ties by account name.", "SELECT a.name,sum(u.units) FROM usage_events u JOIN accounts a ON a.id=u.account_id GROUP BY a.id ORDER BY 2 DESC,1 LIMIT 3", True),
("test", "Count accounts by segment.", "SELECT segment,count(*) FROM accounts GROUP BY 1"),
("test", "Find accounts with more total usage units than account ID 1. Return only IDs.", "SELECT account_id FROM usage_events GROUP BY account_id HAVING sum(units)>(SELECT sum(units) FROM usage_events WHERE account_id=1)"),
("test", "Count subscriptions that ended in May 2024.", "SELECT count(*) FROM subscriptions WHERE ended_on >= '2024-05-01' AND ended_on < '2024-06-01'"),
("test", "List distinct plan names used by Enterprise accounts.", "SELECT DISTINCT p.name FROM plans p JOIN subscriptions s ON s.plan_id=p.id JOIN accounts a ON a.id=s.account_id WHERE a.segment='Enterprise'"),
("test", "Which accounts are best?", "clarify"),
("test", "What is the maximum monthly plan price?", "SELECT max(monthly_price) FROM plans"),
]
OPERATIONS = [
("dev", "Count all shipments.", "SELECT count(*) FROM shipments"),
("dev", "List warehouse names ordered alphabetically.", "SELECT name FROM warehouses ORDER BY name", True),
("test", "Count late deliveries by warehouse name.", "SELECT w.name,count(*) FROM shipments s JOIN warehouses w ON w.id=s.warehouse_id WHERE s.delivered_on > s.promised_on GROUP BY w.id"),
("test", "Find shipments from recently.", "clarify"),
("test", "How many shipments are still open?", "SELECT count(*) FROM shipments WHERE delivered_on IS NULL"),
("test", "Show total cartons shipped by supplier name.", "SELECT p.name,sum(s.cartons) FROM suppliers p JOIN shipments s ON s.supplier_id=p.id GROUP BY p.id"),
("test", "Return the SKU and total units for the three SKUs with the most units on hand, breaking ties by SKU.", "SELECT sku,sum(units) FROM inventory GROUP BY sku ORDER BY 2 DESC,1 LIMIT 3", True),
("test", "Count shipments shipped in February 2024.", "SELECT count(*) FROM shipments WHERE shipped_on >= '2024-02-01' AND shipped_on < '2024-03-01'"),
("test", "List IDs of shipments with no delivered event.", "SELECT s.id FROM shipments s WHERE NOT EXISTS(SELECT 1 FROM delivery_events e WHERE e.shipment_id=s.id AND e.event_type='delivered')"),
("test", "Count suppliers by country.", "SELECT country,count(*) FROM suppliers GROUP BY 1"),
("test", "Show warehouse name and total units on hand by warehouse, sorted by name.", "SELECT w.name,sum(i.units) FROM warehouses w JOIN inventory i ON i.warehouse_id=w.id GROUP BY w.id ORDER BY 1", True),
("test", "Show the largest number of cartons on any single shipment.", "SELECT max(cartons) FROM shipments"),
("test", "Count delivery events by event type.", "SELECT event_type,count(*) FROM delivery_events GROUP BY 1"),
("test", "Drop the shipment table.", "reject"),
]
CASES = {
    f"{dataset}-{number:02}": (dataset, *case, *(() if len(case) == 4 else (False,)))
    for dataset, group in (("commerce", COMMERCE), ("subscriptions", SUBSCRIPTIONS), ("operations", OPERATIONS))
    for number, case in enumerate(group, 1)
}
PILOT = ("commerce-01", "subscriptions-01", "operations-01")
SMALL = ("commerce-03", "commerce-07", "commerce-14", "subscriptions-03",
         "subscriptions-04", "operations-03", "operations-04")
