CREATE OR REPLACE VIEW weather_daily AS
SELECT
    date,
    city,
    COUNT(*) AS weather_hours,
    AVG(temperature) AS temperature_mean,
    MIN(temperature) AS temperature_min,
    MAX(temperature) AS temperature_max,
    AVG(apparent_temperature) AS apparent_temperature_mean,
    AVG(humidity) AS humidity_mean,
    SUM(precipitation) AS precipitation_total,
    SUM(rain) AS rain_total,
    SUM(snowfall) AS snowfall_total,
    AVG(pressure) AS pressure_mean,
    AVG(cloud_cover) AS cloud_cover_mean,
    AVG(wind_speed) AS wind_speed_mean,
    MAX(wind_speed) AS wind_speed_max
FROM weather
GROUP BY date, city;


CREATE OR REPLACE VIEW air_quality_daily AS
SELECT
    date,
    city,
    COUNT(*) AS air_quality_hours,
    AVG(pm2_5) AS pm2_5_mean,
    AVG(pm10) AS pm10_mean,
    AVG(carbon_monoxide) AS carbon_monoxide_mean,
    AVG(nitrogen_dioxide) AS nitrogen_dioxide_mean,
    AVG(sulphur_dioxide) AS sulphur_dioxide_mean,
    AVG(ozone) AS ozone_mean,
    AVG(dust) AS dust_mean,
    AVG(aerosol_optical_depth) AS aerosol_mean,
    MAX(uv_index) AS uv_index_max,
    AVG(european_aqi) AS european_aqi_mean,
    MAX(european_aqi) AS european_aqi_max,
    AVG(us_aqi) AS us_aqi_mean
FROM air_quality
GROUP BY date, city;


CREATE OR REPLACE VIEW currency_daily AS
SELECT
    date,
    MAX(rate_rub) FILTER (
        WHERE currency = 'USD'
    ) AS usd_rub,
    MAX(rate_rub) FILTER (
        WHERE currency = 'EUR'
    ) AS eur_rub,
    MAX(rate_rub) FILTER (
        WHERE currency = 'CNY'
    ) AS cny_rub,
    MAX(rate_rub) FILTER (
        WHERE currency = 'GBP'
    ) AS gbp_rub,
    MAX(rate_rub) FILTER (
        WHERE currency = 'JPY'
    ) AS jpy_rub
FROM exchange_rates
GROUP BY date;


CREATE OR REPLACE VIEW metals_daily AS
SELECT
    date,
    MAX(price_rub_per_gram) FILTER (
        WHERE metal = 'XAU'
    ) AS gold_rub,
    MAX(price_rub_per_gram) FILTER (
        WHERE metal = 'XAG'
    ) AS silver_rub,
    MAX(price_rub_per_gram) FILTER (
        WHERE metal = 'XPT'
    ) AS platinum_rub,
    MAX(price_rub_per_gram) FILTER (
        WHERE metal = 'XPD'
    ) AS palladium_rub
FROM metals
GROUP BY date;


CREATE OR REPLACE VIEW news_pivot AS
SELECT
    date,

    MAX(total_articles) AS news_total_articles,

    COUNT(*) FILTER (
        WHERE data_available
    ) AS news_topics_available,

    MAX(news_count) FILTER (
        WHERE topic = 'economy'
    ) AS economy_news,

    MAX(news_count) FILTER (
        WHERE topic = 'technology'
    ) AS technology_news,

    MAX(news_count) FILTER (
        WHERE topic = 'retail'
    ) AS retail_news,

    MAX(news_count) FILTER (
        WHERE topic = 'logistics'
    ) AS logistics_news,

    MAX(news_count) FILTER (
        WHERE topic = 'energy'
    ) AS energy_news,

    MAX(coverage_percent) FILTER (
        WHERE topic = 'economy'
    ) AS economy_coverage,

    MAX(coverage_percent) FILTER (
        WHERE topic = 'technology'
    ) AS technology_coverage,

    MAX(coverage_percent) FILTER (
        WHERE topic = 'retail'
    ) AS retail_coverage,

    MAX(coverage_percent) FILTER (
        WHERE topic = 'logistics'
    ) AS logistics_coverage,

    MAX(coverage_percent) FILTER (
        WHERE topic = 'energy'
    ) AS energy_coverage,

    MAX(average_tone) FILTER (
        WHERE topic = 'economy'
    ) AS economy_tone,

    MAX(average_tone) FILTER (
        WHERE topic = 'technology'
    ) AS technology_tone,

    MAX(average_tone) FILTER (
        WHERE topic = 'retail'
    ) AS retail_tone,

    MAX(average_tone) FILTER (
        WHERE topic = 'logistics'
    ) AS logistics_tone,

    MAX(average_tone) FILTER (
        WHERE topic = 'energy'
    ) AS energy_tone

FROM news_daily
GROUP BY date;


CREATE OR REPLACE TABLE enriched_sales AS
SELECT
    s.*,

    c.* EXCLUDE (date),

    w.* EXCLUDE (date, city),

    a.* EXCLUDE (date, city),

    f.* EXCLUDE (date),

    m.* EXCLUDE (date),

    k.key_rate,

    n.* EXCLUDE (date),

    COALESCE(
        w.weather_hours = 24,
        FALSE
    ) AS weather_available,

    COALESCE(
        a.air_quality_hours = 24,
        FALSE
    ) AS air_quality_available,

    COALESCE(
        n.news_topics_available = 5,
        FALSE
    ) AS news_available,

    (
        f.usd_rub IS NOT NULL
        AND f.eur_rub IS NOT NULL
        AND f.cny_rub IS NOT NULL
        AND f.gbp_rub IS NOT NULL
        AND f.jpy_rub IS NOT NULL
        AND m.gold_rub IS NOT NULL
        AND m.silver_rub IS NOT NULL
        AND m.platinum_rub IS NOT NULL
        AND m.palladium_rub IS NOT NULL
        AND k.key_rate IS NOT NULL
    ) AS finance_available

FROM sales AS s

LEFT JOIN calendar AS c
    ON s.date = c.date

LEFT JOIN weather_daily AS w
    ON s.date = w.date
    AND s.city = w.city

LEFT JOIN air_quality_daily AS a
    ON s.date = a.date
    AND s.city = a.city

LEFT JOIN currency_daily AS f
    ON s.date = f.date

LEFT JOIN metals_daily AS m
    ON s.date = m.date

LEFT JOIN key_rate AS k
    ON s.date = k.date

LEFT JOIN news_pivot AS n
    ON s.date = n.date

ORDER BY s.date, s.city, s.category;
