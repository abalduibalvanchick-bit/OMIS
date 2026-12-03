SELECT format('ALTER DATABASE %I SET omis.gateway_enabled = %L', current_database(), 'on') \gexec
