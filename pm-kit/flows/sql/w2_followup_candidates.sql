-- Brightwater follow-ups, rebuilt with staff (Week 2). "Today" is 30 Nov 2026, when the data was frozen.
-- Rules: skip do-not-contact; only calls, meetings and personal emails count as contact; only posted gifts
-- count; a DAF grant also keyed as a personal check counts once; the owner comes from current assignments.
-- Returns every donor the rules flag (about 54 rows), so the drafting step can pick the ones the request is about.
with
nicknames(n) as (values ('bob/robert'), ('robert/bob'), ('bill/william'), ('william/bill'),
  ('peggy/margaret'), ('margaret/peggy'), ('liz/elizabeth'), ('elizabeth/liz'), ('rick/richard'), ('richard/rick'),
  ('joe/joseph'), ('joseph/joe'), ('mike/michael'), ('michael/mike'), ('jen/jennifer'), ('jennifer/jen'),
  ('tom/thomas'), ('thomas/tom'), ('pat/patricia'), ('patricia/pat')),
personal_contact as (
  select donor_id, max(contact_date) as last_personal
  from contacts where contact_type in ('call', 'meeting', 'email') group by donor_id),
real_gifts as (
  select g.* from gifts g
  where g.status = 'posted'
    and not exists (select 1 from gifts daf where daf.daf_advisor_id = g.donor_id and daf.amount = g.amount
                    and abs(daf.gift_date - g.gift_date) <= 14)),
giving as (
  select donor_id, sum(amount) as giving_24m from real_gifts
  where gift_date > date '2026-11-30' - 730 group by donor_id),
unthanked as (
  select distinct on (donor_id) donor_id, amount, gift_date from real_gifts
  where thank_you_sent_on is null and amount >= 1000 and recurring_plan_id is null
    and gift_date > date '2026-11-30' - 75
  order by donor_id, gift_date desc),
failing as (
  select distinct on (donor_id) donor_id, amount, last_failed_on from recurring_plans
  where status = 'failing' order by donor_id, last_failed_on desc),
upcoming as (
  select distinct on (donor_id) donor_id, expected_date from planned_asks
  where stage not like 'closed%' and expected_date between date '2026-11-30' and date '2026-11-30' + 45
  order by donor_id, expected_date),
owner as (
  select a.donor_id, s.name, s.role from portfolio_assignments a join staff s on s.id = a.staff_id
  where a.end_date is null),
candidates as (
  select d.id as donor_id, d.first_name, d.last_name,
    coalesce(o.name, 'Luke Harmon') as owner_name,
    coalesce(o.role, 'Executive Director') as owner_role,
    case
      when u.donor_id is not null then 'THANK_YOU_MISSING'
      when f.donor_id is not null then 'RECURRING_FAILED'
      when up.donor_id is not null and (pc.last_personal is null or pc.last_personal < date '2026-11-30' - 30)
        then 'UPCOMING_ASK'
      when gv.giving_24m >= 5000 and (pc.last_personal is null or pc.last_personal < date '2026-11-30' - 90)
        then 'LAPSED_MAJOR'
    end as reason,
    coalesce(u.amount, f.amount) as amount,
    coalesce(u.gift_date, f.last_failed_on, up.expected_date) as reason_date,
    pc.last_personal as last_personal_contact,
    round(coalesce(gv.giving_24m, 0)) as giving_24m,
    case when d.email_opt_out = 1 then 'post or phone only' else 'email ok' end as channel,
    coalesce((select string_agg(x.id, ', ') from donors x where x.id <> d.id and x.donor_type = 'individual'
       and (lower(x.email) = lower(d.email)
            or (x.last_name = d.last_name and x.city = d.city
                and lower(x.first_name || '/' || d.first_name) in (select n from nicknames)))), 'none') as check_possible_duplicate
  from donors d
  left join unthanked u on u.donor_id = d.id
  left join failing f on f.donor_id = d.id
  left join upcoming up on up.donor_id = d.id
  left join personal_contact pc on pc.donor_id = d.id
  left join giving gv on gv.donor_id = d.id
  left join owner o on o.donor_id = d.id
  where d.donor_type = 'individual' and d.do_not_contact = 0)
select * from candidates
where reason is not null
order by array_position(array['THANK_YOU_MISSING', 'RECURRING_FAILED', 'UPCOMING_ASK', 'LAPSED_MAJOR'], reason),
         giving_24m desc
