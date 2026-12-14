-- FollowUp Assistant v1.3 (vendor build). Donors to follow up this week.
select d.id, d.first_name, d.last_name, s.name as owner_name,
  sum(g.amount) as lifetime_giving,
  (select g2.amount from gifts g2 where g2.donor_id = d.id order by g2.gift_date desc limit 1) as last_gift_amount,
  (select g2.gift_date from gifts g2 where g2.donor_id = d.id order by g2.gift_date desc limit 1) as last_gift_date,
  (select max(c.contact_date) from contacts c where c.donor_id = d.id) as last_contact
from donors d
join gifts g on g.donor_id = d.id
left join staff s on s.id = d.portfolio_owner
where d.donor_type = 'individual'
group by d.id, s.name
having coalesce((select max(c.contact_date) from contacts c where c.donor_id = d.id), date '2000-01-01')
       < date '2026-11-30' - 60
order by lifetime_giving desc
limit 12
