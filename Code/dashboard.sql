select *
from (
    select created_at, fire_risk
    from fire_risk_predictions
    order by created_at desc
    limit 15
) t
order by created_at asc;

select *
from (
    select created_at, soil_temp
    from sensor_readings
    where soil_temp is not null
    order by created_at desc
    limit 15
) t
order by created_at asc;

select *
from (
    select created_at, soil_moisture
    from sensor_readings
    where soil_moisture is not null
    order by created_at desc
    limit 15
) t
order by created_at asc;

select *
from (
    select created_at, temperature
    from sensor_readings
    where temperature is not null
    order by created_at desc
    limit 50
) t
order by created_at asc;

select *
from (
    select created_at, humidity
    from sensor_readings
    where humidity is not null
    order by created_at desc
    limit 15
) t
order by created_at asc;


select *
from (
    select created_at, pressure
    from sensor_readings
    where pressure is not null
    order by created_at desc
    limit 15
) t
order by created_at asc;

select *
from (
    select created_at, light
    from sensor_readings
    where light is not null
    order by created_at desc
    limit 15
) t
order by created_at asc;

select frp_est
from fire_risk_predictions
order by created_at desc
limit 1;

select 
  round(fire_risk::numeric, 1),
  case
    when fire_risk < 30 then 'Very Low'
    when fire_risk < 40 then 'Low'
    when fire_risk < 50 then 'Moderate'
    when fire_risk < 75 then 'High'
    else 'Very High'
  end as fire_risk_rating
from fire_risk_predictions
order by created_at desc
limit 1;


