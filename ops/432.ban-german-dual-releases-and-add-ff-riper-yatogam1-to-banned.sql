-- @operation: export
-- @entity: batch
-- @name: Ban German DUAL Releases and Add FF, RiPER, Yatogam1 to Banned Dual Audio Groups
-- @exportedAt: 2026-12-05T09:34:34.793Z
-- @opIds: 1130, 1131, 1132, 1133, 1134, 1135, 1136

-- --- BEGIN op 1130 ( update regular_expression "German DL" )
update "regular_expressions" set "pattern" = '(?=.*\bGERMAN\b)(?=.*\b(?<!WEB[ ._-])([DM]L|DUAL)\b).*' where "name" = 'German DL' and "pattern" = '(?=.*\bGERMAN\b)(?=.*\b(?<!WEB[ ._-])[DM]L\b).*';
-- --- END op 1130

-- --- BEGIN op 1131 ( create regular_expression "FF" )
insert into "regular_expressions" ("name", "pattern", "description", "regex101_id") values ('FF', '(?<=^|[\s.-])FF\b', 'Matches FF when preceded by whitespace, a hyphen or dot', NULL);

insert into "tags" ("name") values ('Release Group') on conflict ("name") do nothing;

INSERT INTO regular_expression_tags (regular_expression_name, tag_name) VALUES ('FF', 'Release Group');

insert into "tags" ("name") values ('Dual Audio') on conflict ("name") do nothing;

INSERT INTO regular_expression_tags (regular_expression_name, tag_name) VALUES ('FF', 'Dual Audio');
-- --- END op 1131

-- --- BEGIN op 1132 ( create regular_expression "RiPER" )
insert into "regular_expressions" ("name", "pattern", "description", "regex101_id") values ('RiPER', '(?<=^|[\s.-])RiPER\b', 'Matches RiPER when preceded by whitespace, a hyphen or dot', NULL);

insert into "tags" ("name") values ('Release Group') on conflict ("name") do nothing;

INSERT INTO regular_expression_tags (regular_expression_name, tag_name) VALUES ('RiPER', 'Release Group');

insert into "tags" ("name") values ('Dual Audio') on conflict ("name") do nothing;

INSERT INTO regular_expression_tags (regular_expression_name, tag_name) VALUES ('RiPER', 'Dual Audio');
-- --- END op 1132

-- --- BEGIN op 1133 ( create regular_expression "Yatogam1" )
insert into "regular_expressions" ("name", "pattern", "description", "regex101_id") values ('Yatogam1', '(?<=^|[\s.-])Yatogam1\b', 'Matches Yatogam1 when preceded by whitespace, a hyphen or dot', NULL);

insert into "tags" ("name") values ('Release Group') on conflict ("name") do nothing;

INSERT INTO regular_expression_tags (regular_expression_name, tag_name) VALUES ('Yatogam1', 'Release Group');

insert into "tags" ("name") values ('Dual Audio') on conflict ("name") do nothing;

INSERT INTO regular_expression_tags (regular_expression_name, tag_name) VALUES ('Yatogam1', 'Dual Audio');
-- --- END op 1133

-- --- BEGIN op 1134 ( update custom_format "Banned Dual Audio Groups" )
INSERT INTO custom_format_conditions (custom_format_name, name, type, arr_type, negate, required)
VALUES ('Banned Dual Audio Groups', 'FF', 'release_group', 'all', 0, 0);

INSERT INTO condition_patterns (custom_format_name, condition_name, regular_expression_name) VALUES ('Banned Dual Audio Groups', 'FF', 'FF');
-- --- END op 1134

-- --- BEGIN op 1135 ( update custom_format "Banned Dual Audio Groups" )
INSERT INTO custom_format_conditions (custom_format_name, name, type, arr_type, negate, required)
VALUES ('Banned Dual Audio Groups', 'RiPER', 'release_group', 'all', 0, 0);

INSERT INTO condition_patterns (custom_format_name, condition_name, regular_expression_name) VALUES ('Banned Dual Audio Groups', 'RiPER', 'RiPER');
-- --- END op 1135

-- --- BEGIN op 1136 ( update custom_format "Banned Dual Audio Groups" )
INSERT INTO custom_format_conditions (custom_format_name, name, type, arr_type, negate, required)
VALUES ('Banned Dual Audio Groups', 'Yatogam1', 'release_group', 'all', 0, 0);

INSERT INTO condition_patterns (custom_format_name, condition_name, regular_expression_name) VALUES ('Banned Dual Audio Groups', 'Yatogam1', 'Yatogam1');
-- --- END op 1136
