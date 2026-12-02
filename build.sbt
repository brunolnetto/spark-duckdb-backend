import sbt._
import Keys._
import sbtassembly.AssemblyPlugin.autoImport._
import sbtassembly.{MergeStrategy, PathList}

val pinnedVersions: Map[String, String] =
  IO.read(file("versions.env")).linesIterator.flatMap { line =>
    val value = line.trim
    if (value.isEmpty || value.startsWith("#")) {
      None
    } else {
      value.split("=", 2) match {
        case Array(key, version) => Some(key.trim -> version.trim)
        case _ => None
      }
    }
  }.toMap

def pinned(name: String): String =
  pinnedVersions.getOrElse(name, sys.error(s"Missing $name in versions.env"))

ThisBuild / organization := "io.github.brunolnetto"
ThisBuild / version := "0.1.0-SNAPSHOT"
ThisBuild / scalaVersion := pinned("SCALA_VERSION")
ThisBuild / description := "Spark extension with an embedded DuckDB execution backend"
ThisBuild / homepage := Some(url("https://github.com/brunolnetto/spark-duckdb-backend"))
ThisBuild / licenses := Seq("Apache-2.0" -> url("https://www.apache.org/licenses/LICENSE-2.0"))

val sparkVersion = pinned("SPARK_VERSION")
val arrowVersion = pinned("ARROW_VERSION")
val duckdbVersion = pinned("DUCKDB_JDBC_VERSION")
val scalatestVersion = pinned("SCALATEST_VERSION")
val javaRelease = pinned("JAVA_VERSION")

val arrowCData = ("org.apache.arrow" % "arrow-c-data" % arrowVersion)
  .exclude("org.apache.arrow", "arrow-vector")
  .exclude("org.apache.arrow", "arrow-memory-core")
  .exclude("org.apache.arrow", "arrow-format")

val sparkProvidedDependencies = Seq(
  "org.apache.spark" %% "spark-sql" % sparkVersion % Provided,
  "org.apache.arrow" % "arrow-vector" % arrowVersion % Provided,
  "org.apache.arrow" % "arrow-memory-core" % arrowVersion % Provided,
  "org.apache.arrow" % "arrow-memory-netty" % arrowVersion % Provided
)

val runtimeDependencies = Seq(
  "org.duckdb" % "duckdb_jdbc" % duckdbVersion,
  arrowCData
)

val sharedSettings = Seq(
  Compile / javacOptions ++= Seq("--release", javaRelease),
  Compile / scalacOptions ++= Seq(
    "-deprecation",
    "-feature",
    "-unchecked",
    s"-release:$javaRelease"
  ),
  Test / scalacOptions ++= Seq("-deprecation", "-feature", "-unchecked"),
  Test / fork := true,
  Test / parallelExecution := false,
  libraryDependencies += "org.scalatest" %% "scalatest" % scalatestVersion % Test,
  scalafmtOnCompile := true,
  assembly / assemblyJarName := s"${name.value}-${version.value}-assembly.jar",
  assembly / assemblyOption := (assembly / assemblyOption).value.withIncludeScala(false),
  assembly / assemblyMergeStrategy := {
    val previous = (assembly / assemblyMergeStrategy).value;
    {
      case PathList("META-INF", "services", xs @ _*) => MergeStrategy.concat
      case PathList("META-INF", xs @ _*)
          if xs.exists(name => Set("sf", "rsa", "dsa", "ec").exists(ext =>
            name.toLowerCase.endsWith("." + ext))) =>
        MergeStrategy.discard
      case "reference.conf" => MergeStrategy.concat
      case path => previous(path)
    }
  }
)

lazy val extension = (project in file("extension"))
  .settings(sharedSettings)
  .settings(
    name := "spark-duckdb-extension",
    libraryDependencies ++= sparkProvidedDependencies ++ runtimeDependencies
  )

lazy val sparkHooksSpike = (project in file("spikes/spark-hooks"))
  .dependsOn(extension)
  .settings(sharedSettings)
  .settings(
    name := "spark-hooks-spike",
    libraryDependencies ++= sparkProvidedDependencies
  )

lazy val arrowExportSpike = (project in file("spikes/arrow-export"))
  .dependsOn(extension)
  .settings(sharedSettings)
  .settings(
    name := "arrow-export-spike",
    libraryDependencies ++= sparkProvidedDependencies
  )

lazy val root = (project in file("."))
  .aggregate(extension, sparkHooksSpike, arrowExportSpike)
  .settings(
    name := "spark-duckdb-backend",
    publish / skip := true,
    Compile / sources := Nil,
    Test / sources := Nil
  )
