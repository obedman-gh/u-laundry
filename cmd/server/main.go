package main

import (
	"context"
	"errors"
	"log/slog"
	"net/http"
	"os"
	"os/signal"
	"syscall"

	"ulaundry/internal/app"
	"ulaundry/internal/config"
	ulhttp "ulaundry/internal/http"
	"ulaundry/internal/http/handler"
	"ulaundry/internal/migrate"
	"ulaundry/internal/platform"
	"ulaundry/internal/repository/postgres"
	"ulaundry/internal/security"
	"ulaundry/internal/service"
	"ulaundry/internal/telemetry"
)

func main() {
	ctx, stop := signal.NotifyContext(context.Background(), os.Interrupt, syscall.SIGTERM)
	defer stop()
	if err := run(ctx); err != nil {
		os.Exit(1)
	}
}

func run(ctx context.Context) error {
	settings, err := config.Load()
	if err != nil {
		telemetry.NewLogger(os.Stdout, slog.LevelInfo).Error("startup.failed", "error_class", "configuration")
		return err
	}
	logger := telemetry.NewLogger(os.Stdout, settings.LogLevel)
	if err := ulhttp.ValidatePublicAssets(http.Dir(settings.HTTP.StaticDir)); err != nil {
		logger.Error("startup.failed", "error_class", "static_assets", "asset_error", err.Error())
		return err
	}
	db, err := platform.OpenDatabase(ctx, settings.Database)
	if err != nil {
		logger.Error("startup.failed", "error_class", "database")
		return err
	}
	schemaCtx, cancel := context.WithTimeout(ctx, settings.Database.PingTimeout)
	err = migrate.RequireCurrent(schemaCtx, db)
	cancel()
	if err != nil {
		logger.Error("startup.failed", "error_class", "schema", "schema_error", err.Error())
		closeErr := db.Close()
		if closeErr != nil {
			logger.Error("shutdown.failed", "error_class", "database_close")
		}
		return errors.Join(err, closeErr)
	}
	logger.Info("startup.database_ready", "environment", settings.Environment)
	store := postgres.New(db)
	uow := service.WithAccessAudit(store, store)
	runtime := service.Runtime{Clock: platform.SystemClock{}, IDs: platform.RandomIDs{}, Tokens: platform.RandomTokens{}}
	use := handler.Dependencies{
		Logger: logger, Operations: service.NewOperations(uow),
		Audit:     service.NewAuditTrail(uow, runtime),
		Shifts:    service.NewShifts(uow, runtime),
		Staff:     service.NewStaffManagement(uow, runtime, platform.Passwords{}),
		Customers: service.NewCustomers(uow, runtime), Catalog: service.NewCatalog(uow, runtime), Orders: service.NewOrders(uow, runtime), Payments: service.NewPayments(uow, runtime),
		Tracking: service.NewTracking(uow, runtime), Reports: service.NewReports(uow, runtime), Auth: service.NewAuth(uow, runtime, platform.Passwords{}, platform.JWTIssuer{Secret: settings.JWTSecret, Issuer: settings.JWTIssuer, Audience: settings.JWTAudience, Lifetime: settings.SessionLifetime}), Health: service.NewHealth(db),
	}
	sameSite := http.SameSiteLaxMode
	if settings.Cookie.SameSite == "strict" {
		sameSite = http.SameSiteStrictMode
	} else if settings.Cookie.SameSite == "none" {
		sameSite = http.SameSiteNoneMode
	}
	use.Sessions = &security.Manager{Tokens: security.Tokens{Secret: settings.JWTSecret, Issuer: settings.JWTIssuer, Audience: settings.JWTAudience, Lifetime: settings.SessionLifetime}, Store: store, Secret: settings.Cookie.Secret, Origin: settings.PublicBaseURL, Secure: settings.Cookie.Secure, SameSite: sameSite, Limiter: &security.Limiter{}, PeerLimit: settings.LoginLimit, PeerWindow: settings.LoginWindow}
	if err := app.New(settings, db, use).Run(ctx); err != nil {
		return err
	}
	return nil
}
