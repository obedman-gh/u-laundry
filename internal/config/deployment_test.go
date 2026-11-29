package config

import (
	"path/filepath"
	"runtime"
	"testing"

	"github.com/joho/godotenv"
)

func TestProductionDeploymentEnvironmentTemplates(t *testing.T) {
	_, source, _, _ := runtime.Caller(0)
	root := filepath.Join(filepath.Dir(source), "..", "..", "deploy")
	env, err := godotenv.Read(filepath.Join(root, "server.env.example"))
	if err != nil {
		t.Fatal(err)
	}
	if _, err := parseMap(env); err == nil {
		t.Fatal("blank production secrets accepted")
	}
	env["JWT_SECRET"], env["COOKIE_SECRET"], env["DB_PASS"] = testJWT, testCookie, "unit-test-db-key-482619"
	c, err := parseMap(env)
	if err != nil {
		t.Fatal(err)
	}
	if c.Environment != Production || !c.Cookie.Secure || c.HTTP.Address != "127.0.0.1:8080" || c.HTTP.StaticDir != "./frontend" || c.Database.SSLMode != "verify-full" || len(c.TrustedOrigins) != 1 || c.TrustedOrigins[0] != c.PublicBaseURL {
		t.Fatal("unsafe production template")
	}
	maintenance, err := godotenv.Read(filepath.Join(root, "migrate.env.example"))
	if err != nil {
		t.Fatal(err)
	}
	maintenance["DB_PASS"] = "unit-test-db-key-824619"
	db, err := ParseDatabase(func(k string) string { return maintenance[k] })
	if err != nil {
		t.Fatal(err)
	}
	if db.User == c.Database.User || db.SSLMode != "verify-full" {
		t.Fatal("maintenance/runtime credentials not separated")
	}
}
